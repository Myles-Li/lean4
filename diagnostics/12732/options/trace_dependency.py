"""Can the raw trace inheritance set affect a visible initializer?

SPDX-License-Identifier: MIT
"""
import argparse
import json
import os
from pathlib import Path
import tempfile

from boundaries import capture
from probe import run, setup


PROVIDER = """module
public import Lean
meta initialize Lean.registerTraceClass `Meta.z12732Hidden (inherited := true)
"""
OBSERVER = """module
public import Lean
import DProvider
meta initialize
  let opts := Lean.Options.empty.setBool `trace.Meta true
  let inherited ← Lean.inheritedTraceOptions.get
  let enabled := Lean.checkTraceOption inherited opts `Meta.z12732Hidden
  let key := if enabled then `z12732On else `z12732Off
  Lean.registerOption key { name := key, declName := key, defValue := false }
"""
USE = """
set_option z12732On true
set_option z12732Off true
#check Nat
"""
SOURCES = {
    "DProvider": PROVIDER,
    "DObserver": OBSERVER,
    "DOrdinary": "module\nimport DObserver\n" + USE,
    "DMeta": "module\nmeta import DObserver\n" + USE,
}


def validate(report, expect):
    for mode in ("ir", "native"):
        for c in report[mode]:
            name = c["module"]
            if (c["lake_exit"], c["watchdog_exit"]) != (1, 0):
                raise ValueError(c)
            if c["verified_files"] != ["bin/lean", "lib/lean/libleanshared.so"]:
                raise ValueError(c)
            for side in ("lake", "lsp"):
                enabled = mode == "native" or name == "DMeta" or (side == "lsp" and expect == "leak")
                unknown = "z12732Off" if enabled else "z12732On"
                line = 5 if enabled else 4
                msg = f"Unknown option `{unknown}`"
                if side == "lake":
                    expected = [f"error: {name}.lean:{line}:0: {msg}", f"info: {name}.lean:6:0: Nat : Type"]
                    if c["lake_messages"] != expected:
                        raise ValueError(c["lake_messages"])
                else:
                    expected = [{"line": line, "severity": 1, "message": msg},
                                {"line": 6, "severity": 3, "message": "Nat : Type"}]
                    if c["lsp"] != expected:
                        raise ValueError(c["lsp"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expect", choices=("leak", "isolated"), required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use a new report file")
    setup(args.bin)
    result = {}
    with tempfile.TemporaryDirectory(prefix="trace-dependent-") as tmp:
        base = Path(tmp).resolve()
        os.environ.update(LAKE_CACHE_DIR=str(base / "cache"), TMPDIR=str(base))
        result["lean"] = run(base, "lean", "--version").strip()
        result["lake"] = run(base, "lake", "--version").strip()
        for mode in ("ir", "native"):
            root = base / mode
            root.mkdir()
            (root / "lakefile.toml").write_text(
                'name = "tracedependent"\n'
                f'precompileModules = {str(mode == "native").lower()}\n'
                '[[lean_lib]]\nname = "Extra"\n'
                f'roots = {json.dumps(list(SOURCES))}\n')
            for name, src in SOURCES.items():
                (root / f"{name}.lean").write_text(src)
            run(root, "lake", "build", "DObserver")
            result[mode] = [capture(root, m) for m in ("DOrdinary", "DMeta")]
        text = json.dumps(result, indent=2, ensure_ascii=False).replace(str(base), "<project>")
    with args.out.open("x", encoding="utf-8") as f:
        f.write(text + "\n")
    validate(result, args.expect)


if __name__ == "__main__":
    main()
