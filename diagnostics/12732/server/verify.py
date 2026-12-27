"""Check paired Linux reports against fixed profiles and current fixture bytes."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re

from replay import EDIT_SEQUENCE, CASES, MODES, DEPENDENCIES
from build import verify as verify_lake


HISTORICAL = ("Baz", "Meta", "Direct", "PrivateCheck", "MetaCheck", "Builtin")
QUICK_PROFILES = ("history", "quick-stock", "quick-patched")
PROFILES = (*QUICK_PROFILES, "base", "patched")
HIDDEN = {"Baz", "PrivateLocal", "HiddenDiamond", "Repeat", "PrivateMetaEdge"}
TOOLS = {"bin/lean", "bin/lake", "lib/lean/libleanshared.so", "lib/lean/libLake_shared.so"}


def require(ok, *detail):
    if not ok:
        raise ValueError(detail)


def check_session(row, version, file_module):
    mode, name = row["mode"], row["module"]
    key = (mode, name, version)
    doc = {"uri": f"file:///PROJECT/{mode}/{file_module}.lean", "version": version}
    require(row["version"] == version, key, "version")
    require(row["sha256"] == sha256(CASES[name].encode()).hexdigest(), key, "input")
    require(row["waitForDiagnostics"] == {"params": doc, "result": {}}, key, "sync")
    require(row["fileProgress"] == {"textDocument": doc, "processing": []}, key, "progress")
    final = row["publishDiagnostics"]
    require(all(final[k] == v for k, v in doc.items()), key, "publication identity")
    require(not final.get("isIncremental"), key, "unexpected incremental publication")
    diags = final["diagnostics"]
    require(row["publication_sizes"][-1] == len(diags), key, "publication size")
    worker = row["worker"]
    require(worker["verified_files"] == ["bin/lean", "lib/lean/libleanshared.so"],
            key, "worker identity")
    libs = worker["project_libraries"]
    if mode == "native" and name != "Absent":
        require(any(p.endswith("_Foo.so") for p in libs), key, "Foo plugin not mapped")
    else:
        require(not libs, key, "unexpected mapped plugin")
    errors = []
    for d in diags:
        require(d["severity"] in (1, 2, 3, 4), key, "invalid severity")
        if d["severity"] == 1:
            start = d["range"]["start"]
            errors.append(dict(line=start["line"] + 1, column=start["character"],
                               message=d["message"].splitlines()[0]))
            if "type mismatch" in d["message"]:
                require("7\nhas type\n  Nat\nbut the option `foo` expects a value of type\n  Bool" in d["message"], key, "type detail")
    require(errors == row["errors"], key, "error extraction")
    info = [d["message"] for d in diags if d["severity"] == 3]
    if name == "Builtin":
        require(info == ["5"], key, "builtin evaluation")
    if name in ("DirectCheck", "PublicCheck"):
        require(info == ["foo : Lean.Option Bool"], key, "missing #check")
    if name.endswith("Local"):
        require("Nat : Type" in info, key, "body did not run")
    return diags


def verify_pair(s, b, profile):
    require(profile in PROFILES, "unknown profile")
    quick = profile in QUICK_PROFILES
    modes, modules = (("ir",), HISTORICAL) if quick else (MODES, tuple(CASES))
    verify_lake(b, modes, modules)
    require(s["launcher"] == ["lake", "serve"], "launcher")
    for key in ("platform", "toolchain", "lean", "lake", "dependencies", "configs"):
        require(s[key] == b[key], "different environments or sources", key)
    require(set(s["toolchain"]) == TOOLS and all(re.fullmatch("[0-9a-f]{64}", h)
            for h in s["toolchain"].values()), "toolchain digests")
    for mode in modes:
        setup = s["prepare"][mode]
        require(setup["exit"] == 0 and setup["command"] == ["lake", "build", *DEPENDENCIES],
                mode, "dependency setup")
    expected_keys = [(m, n) for m in modes for n in modules]
    require([(r["mode"], r["module"]) for r in s["results"]] == expected_keys,
            "missing, duplicated or reordered fresh cases")
    watchdogs = [r["watchdog"] for r in s["results"]]
    workers = [r["worker"]["pid"] for r in s["results"]]
    diagnostics, accepted, rejected, changed = {}, [], [], []
    for r, lake in zip(s["results"], b["results"]):
        name = r["module"]
        key = (r["mode"], name)
        diagnostics[key] = check_session(r, 1, name)
        require(lake["command"] == ["lake", "build", name], key, "Lake target")
        require(r["sha256"] == lake["sha256"], key, "different inputs")
        if r["errors"] != lake["errors"]:
            if not r["errors"]:
                accepted.append(key)
            elif not lake["errors"]:
                rejected.append(key)
            else:
                changed.append(key)
                require(name == "PrivateBadValue" and r["errors"] == [
                    dict(line=4, column=0, message="set_option value type mismatch: The value")
                ], key, "unexpected diagnostic difference")
    expected = {"history": {"Baz"}, "quick-stock": {"Baz"}, "base": HIDDEN}.get(profile, set())
    require(set(accepted) == {("ir", n) for n in expected}, "server-only accepts", accepted)
    require(not rejected, "server-only rejects", rejected)
    require(changed == ([("ir", "PrivateBadValue")] if profile == "base" else []),
            "both reject with differing errors", changed)

    expected_edits = [] if quick else [(m, n) for m in modes for n in EDIT_SEQUENCE]
    require([(r["mode"], r["module"]) for r in s["edits"]] == expected_edits,
            "missing, duplicated or reordered edits")
    for mode in (() if quick else modes):
        rows = [r for r in s["edits"] if r["mode"] == mode]
        watchdogs.append(rows[0]["watchdog"])
        previous_header, previous_pid = None, None
        for version, r in enumerate(rows, 1):
            name = r["module"]
            key = (mode, name)
            require(r["watchdog"] == watchdogs[-1], key, version, "watchdog restart")
            diags = check_session(r, version, EDIT_SEQUENCE[0])
            require(diags == diagnostics[key], key, version, "different fresh and edited diagnostics")
            header = CASES[name].split("\n\n")[0]
            pid = r["worker"]["pid"]
            require((header == previous_header) == (pid == previous_pid),
                    key, version, "unexpected worker lifetime")
            if pid != previous_pid:
                workers.append(pid)
            previous_header, previous_pid = header, pid
    require(len(workers) == len(set(workers)), "worker PID repeated across independent lifetimes")
    require(len(watchdogs) == len(set(watchdogs)), "watchdog PID repeated")
    require(sorted(r["watchdog"] for r in s["sessions"]) == sorted(watchdogs),
            "session ledger")
    require(all(r["exit"] == 0 for r in s["sessions"]), "nonzero launcher exit")
    require(all("falling back" not in r["stderr"].lower() for r in s["sessions"]),
            "unexpected launcher fallback")
    return dict(profile=profile, fresh=len(expected_keys), edited_states=len(expected_edits),
                watchdogs=len(watchdogs), workers=len(workers), server_only_accepts=accepted,
                server_only_rejects=rejected, different_errors=changed)


def test_rejections(s, b, profile):
    """Mutate in-memory copies only. Run after a successful check of the real pair."""
    def false_reject(d, name):
        # Keep the notification and its derived summary consistent.
        # Only comparison against the build should reject this mutation.
        row = next(r for r in d["results"] if r["mode"] == "ir" and r["module"] == name)
        message = "Unknown option `foo`"
        start, end = {"line": 3, "character": 0}, {"line": 3, "character": 19}
        diagnostic = dict(message=message, severity=1, range=dict(start=start, end=end))
        row["publishDiagnostics"]["diagnostics"] = [diagnostic]
        row["publication_sizes"][-1] = 1
        row["errors"] = [dict(line=4, column=0, message=message)]

    probes = {
        "missing row": lambda d: d["results"].pop(),
        "different source": lambda d: d["results"][0].update(sha256="wrong"),
        "wrong URI": lambda d: d["results"][0]["publishDiagnostics"].update(uri="file:///Wrong"),
        "stale version": lambda d: d["results"][0]["publishDiagnostics"].update(version=0),
        "unfinished progress": lambda d: d["results"][0]["fileProgress"].update(processing=[{}]),
        "stale sync": lambda d: d["results"][0]["waitForDiagnostics"]["params"].update(version=0),
        "hidden error": lambda d: next(r for r in d["results"] if r["module"] == "MetaCheck")
            ["publishDiagnostics"]["diagnostics"][0].update(severity=3),
        "wrong worker": lambda d: d["results"][0]["worker"].update(verified_files=[]),
        "unexpected exit": lambda d: d["sessions"][0].update(exit=1),
        "fallback": lambda d: d["sessions"][0].update(stderr="falling back to plain lean"),
        "different library": lambda d: d["toolchain"].update({"lib/lean/libleanshared.so": "0"*64}),
        "wrong error": lambda d: false_reject(d, "MetaCheck"),
        "false rejection of legal meta import": lambda d: false_reject(d, "Meta"),
    }
    if profile not in QUICK_PROFILES:
        probes["missing native code"] = lambda d: next(r for r in d["results"] if r["mode"] == "native")[
            "worker"].update(project_libraries=[])
        probes["worker restart in body"] = lambda d: d["edits"][1]["worker"].update(pid=-1)
    for label, mutate in probes.items():
        copy = deepcopy(s)
        mutate(copy)
        try:
            verify_pair(copy, b, profile)
        except ValueError as e:
            if label == "wrong error":
                require("unexpected diagnostic difference" in str(e), e)
            if label == "false rejection of legal meta import":
                require("server-only rejects" in str(e), e)
            continue
        raise RuntimeError(f"Verifier accepted an invalid record: {label}")
    return list(probes)


def compare_builds(base, patched):
    """Both reports have already passed their individual checks."""
    changed = {("ir", n) for n in HIDDEN | {"PrivateBadValue"}}
    for table in ("results", "edits"):
        for old, new in zip(base[table], patched[table]):
            key = (old["mode"], old["module"])
            before = old["publishDiagnostics"]["diagnostics"]
            after = new["publishDiagnostics"]["diagnostics"]
            if key in changed:
                # The old error in PrivateBadValue changes category. Successful
                # output of the local set_option body must still be preserved.
                before = [d for d in before if d["severity"] != 1]
                after = [d for d in after if d["severity"] != 1]
            require(before == after, table, key, "unrelated diagnostics changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path)
    parser.add_argument("--lake", type=Path)
    parser.add_argument("--profile", choices=PROFILES)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if any((args.server, args.lake, args.profile)):
        if not all((args.server, args.lake, args.profile)):
            parser.error("Specify --server, --lake and --profile together, or omit all three")
        pairs = [(args.server, args.lake, args.profile)]
    else:
        root = Path(__file__).resolve().parent
        pairs = [(root / f"{name}.json", root.parent / "lake" / f"{name}.json", profile)
                 for name, profile in (("rc", "history"), ("feb", "history"),
                                       ("base", "base"), ("patched", "patched"))]
    summaries, libraries, reports = [], [], {}
    for sp, bp, profile in pairs:
        server, lake = (json.loads(p.read_bytes()) for p in (sp, bp))
        summary = verify_pair(server, lake, profile)
        summary["lean"] = server["lean"]
        if args.self_test:
            summary["rejected_mutations"] = test_rejections(server, lake, profile)
        libraries.append(server["toolchain"]["lib/lean/libleanshared.so"])
        summaries.append(summary)
        reports[profile] = server
    require(len(set(libraries)) == len(libraries), "same Lean library across distinct builds")
    if len(pairs) > 1:
        compare_builds(reports["base"], reports["patched"])
    print(json.dumps(summaries, indent=2))


if __name__ == "__main__":
    main()
