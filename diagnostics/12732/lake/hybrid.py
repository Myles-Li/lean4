"""A shared provider, an interpreted bridge and two fresh Lake/editor pairs."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile

from build import command, diagnostic_lines, digest, environment

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from lsp import Client


FILES = {
    "lakefile.toml": """name = "repro12732"

[[lean_lib]]
name = "Provider"
precompileLibrary = true
libName = "Alternate"

[[lean_lib]]
name = "Consumers"
roots = ["Bridge", "PrivateMeta", "Allowed"]
""",
    "Provider.lean": """module
public import Lean
public register_option ordinary12732 : Bool := { defValue := false }
""",
    "Bridge.lean": "module\nmeta import Provider\n",
    "PrivateMeta.lean": "module\nimport Bridge\nset_option ordinary12732 true\n",
    "Allowed.lean": "module\nmeta import Bridge\nset_option ordinary12732 true\n",
}
UNKNOWN = [dict(line=3, column=0, message="Unknown option `ordinary12732`")]


def run(args, root):
    env = environment(root, args)
    os.environ.clear()
    os.environ.update(env)
    prefix = args.bin.resolve().parent
    for filename, text in FILES.items():
        (root / filename).write_bytes(text.encode())
    report = dict(lean=command(root, ["lean", "--version"], env)["output"].strip(),
                  sources={p: digest(root / p) for p in FILES},
                  toolchain={p: digest(prefix / p) for p in (
                      "bin/lean", "bin/lake", "lib/lean/libleanshared.so", "lib/lean/libLake_shared.so")},
                  prepare=command(root, ["lake", "build", "Bridge"], env), rows=[])
    lib = root / ".lake/build/lib/libAlternate.so"
    symbols = command(root, ["nm", "-D", "--defined-only", str(lib)], env)["output"]
    report["initializers"] = sorted(s.split()[-1] for s in symbols.splitlines() if "initialize_" in s)
    for name in ("PrivateMeta", "Allowed"):
        lake = command(root, ["lake", "build", name], env, check=False)
        setup = json.loads((root / f".lake/build/ir/{name}.setup.json").read_bytes())
        plugins = [Path(p if isinstance(p, str) else p["path"]).name for p in setup["plugins"]]
        dynlibs = [Path(p).name for p in setup["dynlibs"]]
        with Client(root, via_lake=True) as client:
            path = Path(f"{name}.lean")
            client.edit(path, (root / path).read_text(), 1)
        report["rows"].append(dict(
            module=name, lake=lake, plugins=plugins, dynlibs=dynlibs, editor=client.last,
            exit=client.proc.returncode, stderr=client.stderr))
    data = json.dumps(report, indent=2, ensure_ascii=False)
    return data.replace(root.as_uri(), "file:///PROJECT").replace(
        str(root), "<project>").replace(str(prefix), "<prefix>")


def verify(report, profile):
    def require(ok, *detail):
        if not ok:
            raise ValueError(detail)
    require(report["sources"] == {k: sha256(v.encode()).hexdigest() for k, v in FILES.items()}, "files")
    require(report["prepare"]["exit"] == 0, "dependencies")
    require("runtime_initialize_repro12732_Provider" in report["initializers"], "provider")
    require(not any(s.endswith("_Bridge") for s in report["initializers"]), "compiled bridge")
    require([r["module"] for r in report["rows"]] == ["PrivateMeta", "Allowed"], "coverage")
    workers, watchdogs = set(), set()
    for row in report["rows"]:
        name, b, e = row["module"], row["lake"], row["editor"]
        require(row["plugins"] == ["libLake_shared.so"] and row["dynlibs"] == ["libAlternate.so"],
                name, "unexpected library setup")
        require(b["command"] == ["lake", "build", name], name, "wrong build command")
        expected = UNKNOWN if name == "PrivateMeta" else []
        require(b["exit"] == len(expected) and diagnostic_lines(name, b["output"]) == expected,
                name, "Lake result", b["output"])
        require(row["exit"] == 0 and "falling back" not in row["stderr"].lower(), name, "server exit")
        doc = dict(uri=f"file:///PROJECT/{name}.lean", version=1)
        require(e["waitForDiagnostics"] == dict(params=doc, result={}), name, "wait")
        require(e["fileProgress"] == dict(textDocument=doc, processing=[]), name, "progress")
        w, pub = e["worker"], e["publishDiagnostics"]
        require(w["verified_files"] == ["bin/lean", "lib/lean/libleanshared.so"], name, "worker")
        require(w["project_libraries"] == [".lake/build/lib/libAlternate.so"], name, "mapped code")
        workers.add(w["pid"])
        watchdogs.add(e["watchdog"])
        require(all(pub[k] == v for k, v in doc.items()) and not pub.get("isIncremental"), name, "doc")
        errors = [dict(line=d["range"]["start"]["line"] + 1, column=d["range"]["start"]["character"],
                       message=d["message"]) for d in pub["diagnostics"] if d["severity"] == 1]
        require(errors == (expected if profile == "patched" else []), name, "server", errors)
        print(profile, name, "Lake", expected, "editor", errors)
    require(len(workers) == len(watchdogs) == 2, "reused server")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile", choices=("base", "patched"), required=True)
    p.add_argument("--bin", type=Path, help="omit to check the existing output")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.bin is not None:
        if args.out.exists():
            p.error("Use a new output file")
        with tempfile.TemporaryDirectory(prefix="hybrid12732-") as work:
            result = run(args, Path(work).resolve())
        with args.out.open("x", encoding="utf-8") as f:
            f.write(result + "\n")
    verify(json.loads(args.out.read_bytes()), args.profile)
