#!/usr/bin/env python3
"""Check the four trace inheritance cases without invoking Lake."""
import argparse
import hashlib
import json
from pathlib import Path

from check import batch_rows, expect
from same_key import FILES, FIXTURES


def expected(name, native, editor, profile):
    conflict = "Invalid option declaration `trace.key12732.inner`: Option already exists"
    if name == "BothVisible" or (name != "JustVisible" and (native or editor and profile == "stock")):
        return [(1, 1, conflict)], True
    use_wrong = (profile == "v1" and editor and name != "JustVisible")
    line = 5 if name == "JustVisible" else 6
    rows = [(line, 3, "child enabled=" + str(use_wrong).lower()),
            (line+6, 3, "direct child enabled"), (line+10, 3, "19003")]
    if use_wrong:
        rows.append((line, 1, "shadowed registration changed trace inheritance"))
    return sorted(rows), False


def check(file, native, profile, cross=False):
    d = json.loads(file.read_text())
    expect(("precompileModules = true" in d["config"]) == native, "wrong mode")
    scripts = ["controls.py", "same_key.py"]
    providers = FIXTURES
    if cross:
        from cross_key import FIXTURES as providers
        scripts.append("cross_key.py")
    expect(d["providers"] == providers and d["cases"].keys() == FILES.keys(), "suite changed")
    for script in scripts:
        expected_hash = hashlib.sha256(Path(__file__).with_name(script).read_bytes()).hexdigest()
        expect(d[script] == expected_hash, f"{script} changed")
    for name, data in d["cases"].items():
        expect(data["source"] == FILES[name], f"{name} differs")
        build, lsp = data["build"], data["lsp"]
        rows, failed = expected(name, native, False, profile)
        expect(batch_rows(name, build) == rows and build["exit"] == int(failed), f"Lake {name}")
        manifest = ("info: controls12732: no previous manifest, creating one from scratch\n"
                    "info: toolchain not updated; no toolchain information found")
        wanted_stderr = manifest if name == "JustVisible" else "error: build failed" if failed else ""
        expect(build["stderr"].strip() == wanted_stderr, build["stderr"])
        expect(build["command"] == ["lake", "build", "Controls." + name], "bad invocation")
        rows, fatal = expected(name, native, True, profile)
        expect(lsp["command"] == ["lake", "serve"] and lsp["exit"] == 0 and
               not lsp["stderr"] and not lsp["notices"] and lsp.get("wait") == {} and
               lsp["uri"] == f"file://<pkg>/Controls/{name}.lean" and lsp["version"] == 1 and
               lsp["publications"] > 0 and "protocol_error" not in lsp, f"LSP session {name}")
        progress = lsp["progress"]
        expect([p["kind"] for p in progress] == ([2] if fatal else []), f"progress {name}")
        got = []
        for x in lsp["diagnostics"]:
            pos = x["range"]["start"]
            expect(pos["character"] == 0, f"column {name}")
            got.append((pos["line"]+1, x["severity"], x["message"].rstrip()))
        expect(sorted(got) == rows, f"LSP {name} {sorted(got)} != {rows}")
        libs = lsp["worker_libraries"]
        expect(len(libs) == 1 and bool(libs[0]) == native, f"worker libraries {name}")
    print(f"{file} matched {profile} in {len(d['cases'])} cases")
    return d["lean"]["stdout"]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ir", type=Path)
    p.add_argument("native", type=Path, nargs="?")
    p.add_argument("--profile", choices=["stock", "v1", "fixed"], default="stock")
    p.add_argument("--cross", action="store_true",
                   help="Check cross_key.py runs with a register_option child.")
    args = p.parse_args()
    version = check(args.ir, False, args.profile, args.cross)
    if args.native:
        expect(check(args.native, True, args.profile, args.cross) == version, "Lean versions differ")
    print(version.strip())
