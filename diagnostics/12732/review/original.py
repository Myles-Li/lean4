"""Re-run the three fenced Lean modules in thorimur's leanprover/lean4#12732.

SPDX-License-Identifier: MIT
"""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
from lsp import Client

URL = "https://github.com/leanprover/lean4/issues/12732"
HASHES = {
    "Foo": "eaf6e06da9712e959ee97bfbd935795335870a16640dd49141fb34bdcd35ed51",
    "Bar": "3be81a3519f09624bfa437768d06f6b36131189dfe01276cde96dd77dd843993",
    "Baz": "630e18ec966324387596b741fdbb35b61ab6d5d6ada2f4abc50fc27f42e42cf5",
}
BAR_HASH = "4e36fc4e370a44bf796b8826aa62d49cc15225f23b233e572934468efa1bb601"
CONFIG = '''name = "report12732"
precompileModules = false

[[lean_lib]]
name = "Fixture"
roots = ["Foo", "Bar", "Baz"]
'''


def check(ok, hint):
    if not ok:
        raise ValueError(hint)


def sources(issue):
    issue = issue.get("issue", issue)
    check(issue.get("number", issue.get("issue_number")) == 12732, "Issue number")
    check(issue.get("html_url", issue.get("url")) == URL, "Issue URL")
    check(issue["user"]["login"] == "thorimur", "Reporter")
    fences = re.findall(r"^`{3}lean4\n(.*?)^`{3}$", issue["body"], flags=re.M | re.S)
    check(len(fences) == 3, "Expected exactly three LF-delimited lean4 fences")
    original = dict(zip(HASHES, (block.encode("utf-8") for block in fences)))
    check({k: sha256(v).hexdigest() for k, v in original.items()} == HASHES,
          "The reporter's blocks changed. Inspect before running.")
    # Copy the last line of Baz exactly, separated from Bar's header by one empty line.
    bar = original["Bar"] + b"\n" + original["Baz"].splitlines(keepends=True)[-1]
    return {"Baz": original, "Bar": {**original, "Bar": bar}}


def project(root, src):
    root.mkdir()
    for name, block in src.items():
        (root / (name + ".lean")).write_bytes(block)
    (root / "lakefile.toml").write_bytes(CONFIG.encode())


def command(root, *args):
    p = subprocess.run(args, cwd=root, text=True, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=120)
    return {"command": list(args), "exit": p.returncode, "output": p.stdout}


def version(root, program):
    reply = command(root, program, "--version")
    check(reply["exit"] == 0, reply)
    return reply["output"].strip()


def digest(path):
    h = sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def observe(work, name, src):
    left, right = work / (name + "-build"), work / (name + "-server")
    project(left, src)
    project(right, src)
    build = command(left, "lake", "build", name)
    prep = command(right, "lake", "build", "Bar" if name == "Baz" else "Foo")
    check(prep["exit"] == 0, prep)
    rel = Path(name + ".lean")
    check(not (right / ".lake/build/lib/lean" / (name + ".olean")).exists(), name)
    text = (right / rel).read_text()
    check((left / rel).read_bytes() == text.encode() == src[name], name)
    pos = {"line": 3, "character": 12}
    check(text.splitlines()[pos["line"]][11:14] == "foo", name)
    with Client(right, via_lake=True) as c:
        c.edit(rel, text, 1)
        hover = c.request("textDocument/hover", {
            "textDocument": {"uri": (right / rel).as_uri()}, "position": pos})
    if hover and "set_option <id>" in hover["contents"]["value"]:
        value = hover["contents"]["value"]
        hover["contents"] = {"kind": hover["contents"]["kind"],
                             "value": "<generic set_option command help>",
                             "sha256": sha256(value.encode()).hexdigest()}
    return dict(
        sha256={key: sha256(value).hexdigest() for key, value in src.items()},
        build=build, prep=prep, launcher=["lake", "serve"], exit=c.proc.returncode,
        stderr=c.stderr, **c.last, position=pos, hover=hover,
    )


def run(args, work):
    bin_dir = args.bin.absolute()
    prefix = bin_dir.parent
    issue = json.loads(args.input.read_text(encoding="utf-8"))
    inputs = sources(issue)
    # Use only the selected toolchain and the operating system search path.
    os.environ.clear()
    os.environ.update(HOME=str(work), TMPDIR=str(work), LANG="C.UTF-8", NO_COLOR="1",
                      PATH=str(bin_dir)+os.pathsep+os.defpath, LEAN_SYSROOT=str(prefix),
                      LEAN_NUM_THREADS="2", LAKE_CACHE_DIR=str(work / "cache"))
    report = dict(
        source=URL, reporter="thorimur", config=CONFIG, profile=args.profile,
        platform=platform.system() + " " + platform.machine(),
        lean=version(work, "lean"), lake=version(work, "lake"),
        toolchain={p: digest(prefix / p) for p in (
            "bin/lean", "bin/lake", "lib/lean/libleanshared.so", "lib/lean/libLake_shared.so")},
        cases={name: observe(work, name, src) for name, src in inputs.items()})
    return json.dumps(report, ensure_ascii=False, indent=2).replace(
        work.as_uri(), "file:///PROJECT").replace(str(work), "<project>").replace(str(prefix), "<prefix>") + "\n"


def verify(d, profile):
    check(d["profile"] == profile and d["source"] == URL and d["reporter"] == "thorimur", "profile")
    check(d["config"] == CONFIG and set(d["cases"]) == {"Bar", "Baz"}, "project")
    check(set(d["toolchain"]) == {"bin/lean", "bin/lake", "lib/lean/libleanshared.so",
                                  "lib/lean/libLake_shared.so"}, "toolchain")
    check(all(re.fullmatch("[0-9a-f]{64}", h) for h in d["toolchain"].values()), "tool hashes")
    pids = set()
    for name, r in d["cases"].items():
        direct = name == "Bar"
        check(r["sha256"] == ({**HASHES, "Bar": BAR_HASH} if direct else HASHES), name)
        b, p = r["build"], r["prep"]
        check(b["command"] == ["lake", "build", name] and b["exit"] == int(not direct), b)
        check(p["command"] == ["lake", "build", "Foo" if direct else "Bar"] and p["exit"] == 0
              and "Build completed successfully" in p["output"], p)
        check(r["launcher"] == ["lake", "serve"] and r["exit"] == 0 and not r["stderr"], name)
        err = "Unknown option `foo`"
        errors = [s for s in b["output"].splitlines() if s.startswith("error: ") and ".lean:" in s]
        check(errors == ([] if direct else ["error: Baz.lean:4:0: " + err]), b)
        check(not direct or "Build completed successfully" in b["output"], name)
        doc = {"uri": f"file:///PROJECT/{name}-server/{name}.lean", "version": 1}
        check(r["waitForDiagnostics"] == {"params": doc, "result": {}}, name)
        check(r["fileProgress"] == {"textDocument": doc, "processing": []}, name)
        worker = r["worker"]
        check(worker["verified_files"] == ["bin/lean", "lib/lean/libleanshared.so"]
              and worker["project_libraries"] == [], worker)
        pids.update((worker["pid"], r["watchdog"]))
        pub = r["publishDiagnostics"]
        check(all(pub[k] == v for k, v in doc.items()), name)
        diags = pub["diagnostics"]
        check(len(diags) == r["publication_sizes"][-1], name)
        reject = not direct and profile == "patched"
        command_range = {"start": {"line": 3, "character": 0}, "end": {"line": 3, "character": 19}}
        if reject:
            check(len(diags) == 1 and diags[0]["severity"] == 1 and diags[0]["message"] == err
                  and diags[0]["range"] == command_range, diags)
        else:
            check(diags == [], diags)
        check(r["position"] == {"line": 3, "character": 12}, name)
        hover = r["hover"]
        check(hover and hover["contents"]["kind"] == "markdown", hover)
        value = hover["contents"]["value"]
        if reject:
            check(value == "<generic set_option command help>" and
                  re.fullmatch("[0-9a-f]{64}", hover["contents"]["sha256"])
                  and hover["range"] == command_range, hover)
        else:
            check(value == ("the docstring" if direct else "the descr"), hover)
            check(hover["range"] == {"start": {"line": 3, "character": 11},
                                     "end": {"line": 3, "character": 14}}, hover)
        print(name, "Lake exit", b["exit"], "LSP diagnostics", len(diags), "hover", value)
    check(len(pids) == 4, "Expected two fresh watchdogs and workers")


def self_test(d, profile):
    changes = [
        ("Baz", "sha256", "Foo", "0"*64),
        ("Bar", "build", "exit", 1),
        ("Baz", "build", "output", "error: Baz.lean:4:0: Unknown identifier"),
        ("Bar", "worker", "verified_files", []),
        ("Baz", "waitForDiagnostics", "result", None),
        ("Bar", "publishDiagnostics", "version", 3),
        ("Baz", "hover", "contents", {"kind": "markdown", "value": "unrelated"}),
        ("Bar", "hover", "range", {}),
    ]
    for case, group, key, value in changes:
        bad = deepcopy(d)
        bad["cases"][case][group][key] = value
        with redirect_stdout(io.StringIO()):
            try:
                verify(bad, profile)
            except ValueError:
                continue
            raise RuntimeError(f"Undetected mutation in {case} {group} {key}")
    print("Rejected", len(changes), "altered reports")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=["base", "patched"], required=True)
    parser.add_argument("--input", type=Path, help="GitHub issue JSON")
    parser.add_argument("--bin", type=Path, help="Directory with lean and lake")
    parser.add_argument("--self-test", action="store_true")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path)
    mode.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.out:
        if not args.input or not args.bin:
            parser.error("--out requires --input and --bin")
        if args.out.exists():
            parser.error("Use a fresh output path")
        with tempfile.TemporaryDirectory(prefix="original12732-") as temp:
            data = run(args, Path(temp).resolve())
        with args.out.open("x", encoding="utf-8") as dest:
            dest.write(data)
        d = json.loads(data)
    else:
        d = json.loads(args.check.read_text(encoding="utf-8"))
    verify(d, args.profile)
    if args.self_test:
        self_test(d, args.profile)
