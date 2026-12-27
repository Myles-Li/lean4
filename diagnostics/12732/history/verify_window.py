"""Verify the archived or replayed October comparison, including two negative controls."""

import copy
import hashlib
import json
from pathlib import Path
import re
import sys

from window import BASE, CONFIG, REVISIONS, TESTS


# Each diagnostic is (severity, one-based line, start column, end column, message).
UNKNOWN = (1, 4, 0, 19, "Unknown option `foo`")
HIDDEN = (1, 4, 7, 10, "Unknown identifier `foo`")
VISIBLE = (3, 4, 0, 6, "foo : Lean.Option Bool")
EXPECTED = {
    "Baz": UNKNOWN, "Meta": UNKNOWN, "Direct": None, "ViaPublic": None,
    "PrivateCheck": HIDDEN, "MetaCheck": HIDDEN,
    "DirectCheck": VISIBLE, "PublicCheck": VISIBLE,
    "Missing": (1, 4, 0, 33, "Unknown option `noSuchOption12732`"),
    "Builtin": (3, 5, 0, 5, "5"),
}


def require(test, where):
    if not test:
        raise ValueError(f"Unexpected record at {where}")


def verify(report, day):
    tag = f"nightly-2025-10-{day}"
    rev = REVISIONS[tag]
    require(report["tag"] == tag and report["revision"] == rev and rev in report["lean"], tag)
    require(report["base"] == BASE and report["cases"] == TESTS and
            report["lakefile.toml"] == CONFIG and report["launcher"] == ["lake", "serve"], "inputs")
    require(set(report["builds"]) == set(report["servers"]) == set(EXPECTED), "coverage")
    for key in ("builds", "servers"):
        p = report["prepare"][key]
        require(p["command"] == ["lake", "build", *BASE] and p["exit"] == 0, key)
    workers, watchdogs = set(), set()
    for name, outcome in EXPECTED.items():
        b = report["builds"][name]
        s = report["servers"][name]
        require(b["sha256"] == s["sha256"] == hashlib.sha256(TESTS[name].encode()).hexdigest(),
                name + " hash")
        lake = None if day == 16 and name == "Meta" else outcome
        server = None if day == 16 and name in ("Baz", "Meta") else outcome
        lines = re.findall(r"^(?:error|warning|info): .+?\.lean:\d+:\d+: .+$", b["output"], re.M)
        desired = []
        if lake:
            sev, line, col, _, message = lake
            kind = "error" if sev == 1 else "info"
            desired = [f"{kind}: {name}.lean:{line}:{col}: {message}"]
        code = 1 if lake and lake[0] == 1 else 0
        require(b["command"] == ["lake", "build", name] and b["exit"] == code and
                lines == desired, name + " Lake")
        doc = {"uri": f"file:///PROJECT/servers/{name}.lean", "version": 1}
        pub = s["publishDiagnostics"]
        require(s["waitForDiagnostics"] == {"params": doc, "result": {}} and
                s["fileProgress"] == {"processing": [], "textDocument": doc} and
                all(pub[k] == v for k, v in doc.items()) and
                s["publication_sizes"][-1] == len(pub["diagnostics"]), name + " synchronization")
        actual = []
        for d in pub["diagnostics"]:
            start, end = d["range"]["start"], d["range"]["end"]
            require(start["line"] == end["line"], name + " multiline diagnostic")
            actual.append((d["severity"], start["line"] + 1, start["character"],
                           end["character"], d["message"]))
        require(actual == ([server] if server else []), name + " LSP")
        require(s["exit"] == 0 and s["stderr"] == "" and s["worker"]["project_libraries"] == []
                and s["worker"]["verified_files"] == ["bin/lean", "lib/lean/libleanshared.so"],
                name + " process")
        workers.add(s["worker"]["pid"])
        watchdogs.add(s["watchdog"])
    require(len(workers) == len(watchdogs) == len(EXPECTED), "fresh sessions")


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    for day in (15, 16):
        report = json.loads((folder / f"oct{day}.json").read_text(encoding="utf-8"))
        verify(report, day)
        print(f"October {day}: verified {len(EXPECTED)} builds and {len(EXPECTED)} fresh sessions")
    for key, case, reason in [("servers", "Baz", "Baz LSP"), ("builds", "Meta", "Meta Lake")]:
        bad = copy.deepcopy(report)
        if key == "servers":
            source = bad[key]["Missing"]["publishDiagnostics"]["diagnostics"]
            bad[key][case]["publishDiagnostics"]["diagnostics"] = source
            bad[key][case]["publication_sizes"][-1] = len(source)
        else:
            bad[key][case]["exit"] = 1
        try:
            verify(bad, 16)
        except ValueError as e:
            require(str(e).endswith(reason), "negative control")
        else:
            raise RuntimeError("Mutated receipt passed validation")
    print("Rejected both mutated receipts")


if __name__ == "__main__":
    main()
