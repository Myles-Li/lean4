#!/usr/bin/env python3
"""Check the complete controls matrix against explicit expectations, without running Lean."""
import argparse
import hashlib
import json
import re
from pathlib import Path

import controls


DUP = "Invalid option declaration `pair12732`: Option already exists"
GUARD = ("❌️ Docstring on `#guard_msgs` does not match generated message:\n\n"
         "- error: Unknown option `pair12732`\n+")
NO_ACCESS = ("Invalid `meta` definition `_eval`, `{}` is not accessible here"
             "; consider adding `public meta import Controls.Bridge`")


def expect(condition, message):
    if not condition:
        raise ValueError(message)


def expected(name, native, editor, fixed, late_loss, trace_loss=False, runtime_view=False):
    """Return (1-based source line, severity, text) plus fatal import status."""
    exposes = native or (editor and not fixed)
    if name == "Both" or (name in ("Collision", "Reverse") and exposes):
        return [(1, 1, DUP)], True
    rows = []
    if name in ("Collision", "Reverse", "SecondOnly"):
        rows.append((5 if name == "SecondOnly" else 6, 3, "second=23"))
    if name in ("Scope", "LegacyScope", "MetaScope"):
        off = int(name == "LegacyScope")
        rows.extend([(6-off, 3, "scoped=false"), (10-off, 3, "restored=true"),
                     (17-off, 3, "alias and manual OK")])
    if name == "Mixed" and not exposes:
        rows.append((5, 1, "Unknown option `run12732`"))
    if name == "Hidden" and not exposes:
        for i, key in enumerate(("pair12732", "run12732", "other12732", "manual12732",
                                 "trace.controls12732"), 4):
            rows.append((i, 1, f"Unknown option `{key}`"))
    if name == "Guard" and exposes:
        rows.append((5, 1, GUARD))
    if name in ("Trace", "TraceMeta"):
        value = "true" if exposes or name == "TraceMeta" or (editor and runtime_view) else "false"
        if name == "Trace" and editor and not native and trace_loss:
            rows.append((6, 1, "inherited trace class outlived its registration"))
            rows.append((6, 3, "child registered=false, enabled=true"))
        else:
            rows.append((6, 3, f"child registered={value}, enabled={value}"))
    if name in ("Eval", "EvalMeta", "Late", "LateMeta"):
        if name in ("Eval", "Late") and not editor:
            rows.append((4, 1, NO_ACCESS.format("fromBridge" if name == "Eval" else "lateLookup")))
        elif name == "Late" and fixed and not native and late_loss:
            rows.append((4, 1, "Unknown option `run12732`"))
        else:
            rows.append((4, 3, "12732" if name.startswith("Eval") else "12733"))
    rows.append((len(controls.CASES[name].splitlines()), 3, "19003"))
    return rows, False


def batch_rows(name, build):
    lines = build["stdout"].splitlines()
    out = []
    for idx, line in enumerate(lines):
        match = re.match(r"^(error|info|warning): (.*?):(\d+):(\d+): (.*)$", line)
        if not match:
            continue
        level, path, row, col, msg = match.groups()
        expect(path == f"Controls/{name}.lean" and col == "0", line)
        if msg.startswith("❌"):
            msg = "\n".join(lines[idx:idx+4])
            msg = msg.split(": ", 2)[-1]
        out.append((int(row), {"error": 1, "warning": 2, "info": 3}[level], msg.rstrip()))
    return sorted(out)


def check_case(name, data, native, fixed, late_loss, trace_loss=False, runtime_view=False):
    expect(data["source"] == controls.CASES[name], "fixture text differs")
    build, lsp = data["build"], data["lsp"]
    want, _ = expected(name, native, False, fixed, late_loss)
    got = batch_rows(name, build)
    expect(got == want, f"Lake {got} != {want}")
    fail = any(m[1] == 1 for m in want)
    expect(build["command"] == ["lake", "build", "Controls." + name], "unexpected command")
    expect(build["exit"] == int(fail), "wrong Lake exit code")
    expect(build["stderr"].strip() == ("error: build failed" if fail else ""), build["stderr"])
    want, fatal = expected(name, native, True, fixed, late_loss, trace_loss, runtime_view)
    expect(lsp.get("wait") == {} and lsp["version"] == 1 and lsp["publications"] > 0 and
           lsp["uri"] == f"file://<pkg>/Controls/{name}.lean", "missing synchronization")
    expect(lsp["command"] == ["lake", "serve"] and lsp["exit"] == 0 and
           "protocol_error" not in lsp and not lsp["stderr"] and not lsp["notices"],
           "server failure")
    progress = lsp["progress"]
    if fatal:
        expect(progress and all(p["kind"] == 2 for p in progress), "expected fatal import")
    else:
        expect(progress == [], "incomplete file")
    got = []
    for d in lsp["diagnostics"]:
        start = d["range"]["start"]
        expect(start["character"] == 0, f"diagnostic column {start['character']}")
        got.append((start["line"]+1, d["severity"], d["message"].rstrip()))
    expect(sorted(got) == want, f"LSP {got} != {want}")
    libs = lsp["worker_libraries"]
    expect(len(libs) == 1, f"expected one worker, found {len(libs)}")
    configured = [p["path"] for p in data["plugins"] if p["path"].startswith("<pkg>/")]
    if native:
        # A duplicate can terminate the import sequence before the last plugin is mapped.
        expect(configured and libs[0], "native libraries missing")
        expect(sorted(configured[:len(libs[0])]) == libs[0] and
               (fatal or len(libs[0]) == len(configured)), "worker mapping disagrees with setup")
    else:
        expect(not configured and not libs[0], "unexpected native library")
    return fail, any(r[1] == 1 for r in want)


def check(file, native, fixed=False, late_loss=False, trace_loss=False, runtime_view=False):
    data = json.loads(file.read_text())
    expect(data["providers"] == controls.PROVIDERS, "providers changed")
    expect(data["script_sha256"] == hashlib.sha256(Path(controls.__file__).read_bytes()).hexdigest(),
           "controls.py digest differs")
    expect(data["prep"]["exit"] == 0, "provider build failed")
    expect(data["cases"].keys() == controls.CASES.keys(), "incomplete suite")
    expect(("precompileModules = true" in data["config"]) == native, "wrong mode")
    outcomes = {}
    for name, entry in data["cases"].items():
        try:
            outcomes[name] = check_case(name, entry, native, fixed, late_loss, trace_loss, runtime_view)
        except (KeyError, ValueError) as error:
            raise ValueError(f"{file} {name}: {error}") from error
    print(f"{file} passed {len(outcomes)} controls")
    for pair in [(True, False), (False, True)]:
        print("  " + ("Lake-only rejections" if pair[0] else "LSP-only rejections"),
              [k for k, flag in outcomes.items() if flag == pair])
    return data["lean"]["stdout"]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ir", type=Path)
    p.add_argument("native", type=Path, nargs="?")
    p.add_argument("--fixed", action="store_true")
    p.add_argument("--expect-late-loss", action="store_true",
                   help="Require the documented loss of a server-only runtime lookup in Late.")
    p.add_argument("--expect-v1-trace-loss", action="store_true",
                   help="Require the additional Trace failure in the rejected V1 experiment.")
    p.add_argument("--runtime-view", action="store_true",
                   help="Require the editor's raw runtime view to retain the inherited trace.")
    args = p.parse_args()
    if (args.expect_late_loss or args.expect_v1_trace_loss) and not args.fixed:
        p.error("loss checks require --fixed")
    if args.runtime_view and (not args.fixed or args.expect_late_loss or args.expect_v1_trace_loss):
        p.error("--runtime-view requires --fixed without either loss mode")
    v1 = check(args.ir, False, args.fixed, args.expect_late_loss, args.expect_v1_trace_loss,
               args.runtime_view)
    if args.native:
        v2 = check(args.native, True, args.fixed, args.expect_late_loss)
        expect(v1 == v2, "Lean versions differ")
    print(v1.strip())
