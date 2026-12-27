"""Probe option completions and hovers against diagnostics from real Lake builds.

SPDX-License-Identifier: MIT
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from lsp import Client


PROVIDER = """module
public import Lean

/-- DOC direct 12732. -/
public meta register_option z12732Meta : Bool := { defValue := false, descr := "DESC direct 12732." }
namespace Inner12732
/-- DOC namespace 12732. -/
public meta register_option z12732Key : Bool := { defValue := false, descr := "DESC namespace 12732." }
end Inner12732
/-- DOC runtime 12732. -/
public register_option z12732Runtime : Bool := { defValue := false, descr := "DESC runtime 12732." }
meta initialize
  Lean.registerOption `z12732Raw {
    name := `z12732Raw
    declName := `z12732NeverDeclared
    defValue := false
    descr := "DESC manual 12732."
  }
  Lean.registerTraceClass `z12732Trace
"""
DEPS = {
    "OProvider": PROVIDER,
    "OHidden": "module\nimport OProvider\n",
    "OOpen": "module\npublic import OProvider\n",
}
CASES = {
    "OOrdinary": "import OHidden",
    "OMeta": "meta import OHidden",
    "ODirect": "import OProvider",
    "OPublic": "import OOpen",
    "OAbsent": "import Init",
}
KEYS = {
    "z12732Meta": "direct 12732",
    "z12732Key": "namespace 12732",
    "z12732Runtime": "runtime 12732",
    "z12732Raw": "manual 12732",
    "trace.z12732Trace": "enable/disable tracing",
    "Inner12732.z12732Key": None,
    "z12732Missing": None,
    "pp.universes": "display universe",
}
SETTINGS = [(key, "true") for key in KEYS] + [("z12732Meta", "7")]
PREFIXES = ["z12732", "pp.univer"]
CHECKS = ["z12732Meta", "Inner12732.z12732Key", "z12732Key",
          "z12732Runtime", "z12732Raw", "Nat"]


def source(imports):
    lines = ["module", imports, ""]
    lines.extend(f"set_option {key} {val}" for key, val in SETTINGS)
    lines.extend(f"set_option {prefix} true" for prefix in PREFIXES)
    lines.extend(f"#check {ident}" for ident in CHECKS)
    return "\n".join(lines) + "\n"


def files(mode):
    config = ('name = "optionprobe"\n'
              f'precompileModules = {str(mode == "native").lower()}\n'
              '[[lean_lib]]\nname = "Probe"\n'
              f'roots = {json.dumps(list(DEPS) + list(CASES))}\n')
    inputs = {**DEPS, **{k: source(v) for k, v in CASES.items()}}
    return {"lakefile.toml": config, **{f"{k}.lean": v for k, v in inputs.items()}}


def run(root, *args, expected=0):
    r = subprocess.run(args, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=180)
    if r.returncode != expected:
        raise RuntimeError(f"{args} returned {r.returncode}\n{r.stdout}")
    return r.stdout


def kind(message):
    if "Unknown option" in message:
        return "unknown"
    if "set_option value type mismatch" in message:
        return "mistyped"
    if "Unknown identifier" in message or "Unknown constant" in message:
        return "unresolved"
    raise RuntimeError(f"Unexpected diagnostic: {message}")


def classify(root, path):
    # Unregistered prefixes and a missing identifier force a failing build.
    out = run(root, "lake", "build", path.stem, expected=1)
    pattern = rf"^error: (?:.*[/\\])?{re.escape(path.name)}:(\d+):(\d+): (.+)$"
    errors = re.findall(pattern, out, re.M)
    if not errors:
        raise RuntimeError(out)
    by_line = {int(line) - 1: kind(message) for line, _, message in errors}
    if len(by_line) != len(errors):
        raise RuntimeError(out)
    return by_line, [line for line in out.splitlines() if re.match(pattern, line)]


def at(client, path, method, line, column):
    params = {"textDocument": {"uri": path.as_uri()},
              "position": {"line": line, "character": column}}
    return client.request("textDocument/" + method, params)


def probe(root, path):
    batch, messages = classify(root, path)
    observations = []
    source_text = path.read_text()
    lines = source_text.splitlines()
    with Client(root) as client:
        diagnostics = client.edit(path, source_text, 1)
        worker = client.last["worker"]
        if worker is not None:
            worker = {k: v for k, v in worker.items() if k != "pid"}
        errors = [d for d in diagnostics if d.get("severity") == 1]
        lsp = {d["range"]["start"]["line"]: kind(d["message"]) for d in errors}
        if len(lsp) != len(errors):
            raise RuntimeError(errors)
        items = {}
        for prefix in PREFIXES:
            index = lines.index(f"set_option {prefix} true")
            if any(status.get(index) != "unknown" for status in (batch, lsp)):
                raise RuntimeError(f"Missing unknown-option control: {prefix}")
            response = at(client, path, "completion", index, len("set_option " + prefix))
            for item in response["items"]:
                if item["label"] in KEYS:
                    if item["label"] in items:
                        raise RuntimeError(f"Duplicate completion: {item}")
                    span = {"start": {"line": index, "character": len("set_option ")},
                            "end": {"line": index, "character": len("set_option " + prefix)}}
                    edit = item["textEdit"]
                    if edit["insert"] != span or edit["replace"] != span:
                        raise RuntimeError(f"Unexpected edit: {edit}")
                    items[item["label"]] = {k: item[k] for k in ("detail", "textEdit", "kind")
                                            if k in item}
        for key, value in SETTINGS:
            index = lines.index(f"set_option {key} {value}")
            hover = at(client, path, "hover", index, len("set_option ") + 2)
            content = hover["contents"]["value"] if hover else ""
            token = KEYS[key]
            hover_match = bool(content) and token is not None and token in content
            if content and not hover_match and "set_option <id>" not in content:
                raise RuntimeError(f"Unrecognized hover: {content}")
            if "set_option <id>" in content:
                content = "<generic set_option command help>"
            offered = key in items
            if offered:
                item = items[key]
                if token is None or token not in item["detail"] or item["textEdit"]["newText"] != key:
                    raise RuntimeError(f"Unexpected completion: {item}")
            observations.append({
                "option": key, "value": value, "lake": batch.get(index, "accepted"),
                "lsp": lsp.get(index, "accepted"), "offered": offered,
                "option_hover": hover_match, "hover": content,
            })
        checks = {}
        for ident in CHECKS:
            index = lines.index("#check " + ident)
            checks[ident] = [status.get(index, "accepted") for status in (batch, lsp)]
    if not any(d.get("severity") == 3 and d["message"].startswith("Nat :") for d in diagnostics):
        raise RuntimeError(f"Missing successful end marker in {path.name}: {diagnostics}")
    return {"module": path.stem, "import": CASES[path.stem], "worker": worker, "rows": observations,
            "checks_lake_lsp": checks, "items": items, "lake_error_headers": messages,
            "lsp_errors": [dict(line=d["range"]["start"]["line"] + 1, message=d["message"])
                           for d in errors]}


def assess(report, expectation):
    problems = []
    mode = report["mode"]
    if [c["module"] for c in report["cases"]] != list(CASES):
        raise ValueError("Missing or reordered cases")
    for case in report["cases"]:
        module = case["module"]
        exposed = module in {"ODirect", "OPublic"}
        available = module != "OAbsent"
        public = {"z12732Meta", "Inner12732.z12732Key", "z12732Runtime"}
        native = mode == "native" and available
        worker = case.get("worker")
        if not worker:
            problems.append([module, "missing Linux worker metadata"])
        else:
            if sorted(worker["verified_files"]) != ["bin/lean", "lib/lean/libleanshared.so"]:
                problems.append([module, "unverified toolchain"])
            libs = worker["project_libraries"]
            if native != any(lib.endswith("OProvider.so") for lib in libs):
                problems.append([module, "project library mismatch"])
        if [(r["option"], r["value"]) for r in case["rows"]] != SETTINGS:
            raise ValueError("Missing or reordered settings")
        for ident in CHECKS:
            expected = "accepted" if ident == "Nat" or (exposed and ident in public) else "unresolved"
            if case["checks_lake_lsp"][ident] != [expected] * 2:
                problems.append([module, ident, "unexpected #check"])
        for row in case["rows"]:
            key, val = row["option"], row["value"]
            known = KEYS[key] is not None and (
                key == "pp.universes" or native or module == "OMeta"
                or (exposed and key != "z12732Runtime"))
            expected = "mistyped" if val == "7" else "accepted"
            if row["lake"] != (expected if known else "unknown"):
                problems.append([module, key, val, "batch changed"])
            if expectation == "observe":
                continue
            visible = known or (expectation == "baseline" and available and KEYS[key] is not None)
            if row["lsp"] != (expected if visible else "unknown"):
                problems.append([module, key, val, "diagnostic"])
            if row["offered"] != visible or (key in case["items"]) != visible:
                problems.append([module, key, val, "completion"])
            if row["option_hover"] != visible:
                problems.append([module, key, val, "hover availability"])
            if visible and key in {"z12732Meta", "z12732Key", "z12732Runtime"}:
                marker = "DOC " if exposed else "DESC "
                if not row["hover"].startswith(marker):
                    problems.append([module, key, val, "hover source"])
    return problems


def setup(bin_dir):
    bin_dir = bin_dir.absolute()
    prefix = bin_dir.parent
    if not all((bin_dir / tool).is_file() for tool in ("lean", "lake")):
        raise ValueError("Expected lean and lake in --bin")
    for name in ("LEAN_PATH", "LEAN_SRC_PATH", "LEAN", "LAKE", "LEAN_GITHASH", "ELAN_TOOLCHAIN",
                 "LAKE_HOME", "LAKE_OVERRIDE_LEAN", "LEAN_WORKER_PATH", "LAKE_ARTIFACT_CACHE",
                 "LAKE_RESTORE_ARTIFACTS", "LAKE_PKG_URL_MAP"):
        os.environ.pop(name, None)
    os.environ.update(PATH=str(bin_dir) + os.pathsep + os.environ["PATH"],
                      LEAN_SYSROOT=str(prefix), LEAN_NUM_THREADS="2", NO_COLOR="1")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("native", "ir"), default="ir")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bin", type=Path, required=True, help="Lean toolchain bin directory")
    parser.add_argument("--expect", choices=("baseline", "parity", "observe"), default="observe")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use a new report file")
    setup(args.bin)
    with tempfile.TemporaryDirectory(prefix="option-probe-") as tmp:
        root = Path(tmp).resolve()
        os.environ.update(LAKE_CACHE_DIR=str(root / "cache"), TMPDIR=str(root))
        for filename, content in files(args.mode).items():
            (root / filename).write_bytes(content.encode())
        digest = {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(root.glob("*"))
                  if p.is_file()}
        result = {"mode": args.mode, "sources": digest, "lean": run(root, "lean", "--version").strip(),
                  "lake": run(root, "lake", "--version").strip(), "cases": []}
        run(root, "lake", "build", "OHidden", "OOpen")
        for case in CASES:
            result["cases"].append(probe(root, root / f"{case}.lean"))
    discrepancies = []
    for case in result["cases"]:
        for row in case["rows"]:
            known = row["lake"] != "unknown"
            if row["lsp"] != row["lake"] or row["option_hover"] != known or row["offered"] != known:
                discrepancies.append([case["module"], row["option"], row["value"]])
    result["discrepancies"] = discrepancies
    result["expectation"] = args.expect
    result["failures"] = assess(result, args.expect)
    with args.out.open("x", encoding="utf-8") as f:
        f.write(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(discrepancies)} rows differ from batch expectations")
    if result["failures"]:
        raise SystemExit(result["failures"])


if __name__ == "__main__":
    main()
