"""Check the adapted upstream linter experiment offline, including its expected failure."""

import argparse
import hashlib
import json
from pathlib import Path

from lint_module import ADDITIONS, CONFIG, FIXTURE, IMPORTS, ORIGINAL, REVISION, digest


UNKNOWN = "Unknown option `linter.dummyMarker`"


def check(ok, what):
    if not ok:
        raise ValueError(what)


def verify(d, patch_hash=None):
    check(d["revision"] == REVISION and d["fixture"] == FIXTURE and d["upstream_sha256"] == ORIGINAL,
          "upstream identity")
    check(d["additional_files"] == ADDITIONS and d["lakefile_append"] == CONFIG, "added inputs")
    check(d["candidate_sha256"] == patch_hash, "candidate identity")
    check(d["launcher"] == ["lake", "serve"], "server launcher")
    for mode in ("builds", "servers"):
        prep = d["prepare"][mode]
        check(prep["command"] == ["lake", "build", "Clean", "Main", "Linters", "Bridge"]
              and prep["exit"] == 0, mode + " preparation")
        check(set(d[mode]) == set(IMPORTS), mode + " consumer names")
    for name, code in (("Clean", 0), ("Main", 1)):
        r = d["lint"][name]
        check(r["command"] == ["lake", "lint", "--builtin-only", name] and r["exit"] == code,
              name + " lint")
    lint = d["lint"]["Main"]["output"]
    for item in ("shouldBeFlaggedDummyMarker name ends with 'DummyMarker'",
                 "publicUnusedLet", "privateUnusedLet"):
        check(item in lint, "expected linter output " + item)
    check("shouldNotBeFlaggedPrivateDummyMarker" not in lint, "private declaration flagged")
    workers, watchdogs = set(), set()
    for name in IMPORTS:
        b, s = d["builds"][name], d["servers"][name]
        sha = hashlib.sha256(ADDITIONS[f"{name}.lean"].encode()).hexdigest()
        check(b["sha256"] == s["sha256"] == sha, name + " consumer contents")
        bad = name == "ViaPrivate"
        check(b["command"] == ["lake", "build", name] and b["exit"] == int(bad), name + " exit")
        lines = b["output"].splitlines()
        errors = [x for x in lines if x.startswith("error: ") and x != "error: build failed"]
        check(errors == ([f"error: {name}.lean:3:0: {UNKNOWN}"] if bad else []), name + " Lake errors")
        check(f"info: {name}.lean:4:0: Nat : Type" in lines, name + " Lake end marker")
        check(s["exit"] == 0 and "falling back" not in s["stderr"], name + " server status")
        worker = s["worker"]
        check(worker["verified_files"] == ["bin/lean", "lib/lean/libleanshared.so"]
              and not worker["project_libraries"], name + " worker identity")
        workers.add(worker["pid"])
        watchdogs.add(s["watchdog"])
        doc = {"uri": f"file:///PROJECT/servers/{name}.lean", "version": 1}
        check(s["waitForDiagnostics"] == {"params": doc, "result": {}}
              and s["fileProgress"] == {"textDocument": doc, "processing": []}, name + " barrier")
        pub = s["publishDiagnostics"]
        check(all(pub[k] == v for k, v in doc.items())
              and s["publication_sizes"][-1] == len(pub["diagnostics"]), name + " publication")
        actual = [(x["severity"], x["range"]["start"]["line"], x["message"])
                  for x in pub["diagnostics"]]
        expected = [(3, 3, "Nat : Type")]
        if bad and patch_hash:
            expected.append((1, 2, UNKNOWN))
        check(sorted(actual) == sorted(expected), f"{name} diagnostics {actual}")
    check(len(workers) == len(watchdogs) == 4, "repeated server process")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("patched", type=Path, nargs="?")
    p.add_argument("--patch", type=Path)
    args = p.parse_args()
    if bool(args.patched) != bool(args.patch):
        p.error("Supply the candidate report and --patch together")
    a = json.loads(args.base.read_text(encoding="utf8"))
    verify(a)
    print("Baseline verified: 4 builds, 4 fresh sessions, 2 lint controls")
    if args.patched:
        b = json.loads(args.patched.read_text(encoding="utf8"))
        verify(b, digest(args.patch))
        for key in ("lib/lean/libleanshared.so", "lib/lean/Lean/Data/Options.olean",
                    "lib/lean/Lean/Compiler/InitAttr.olean"):
            check(a["tool_sha256"][key] != b["tool_sha256"][key], "unchanged " + key)
        print("Candidate verified: 4 builds, 4 fresh sessions, 2 lint controls")


if __name__ == "__main__":
    main()
