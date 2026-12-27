"""Two boundaries of the option visibility test, separate from its row counts.

SPDX-License-Identifier: MIT
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from probe import Client, run, setup


SOURCES = {
    "PProvider": """module
public import Lean
/-- Private named registration. -/
private meta register_option z12732Private : Bool := { defValue := false, descr := "private registration" }
""",
    "PUse": """module
import PProvider
set_option z12732Private true
#check Nat
""",
    "TProvider": """module
public import Lean
meta initialize Lean.registerTraceClass `Meta.z12732Child (inherited := true)
""",
    "TBridge": "module\nimport TProvider\n",
    "TUse": """module
import Lean
import TBridge
run_cmd do
  let s ← Lean.inheritedTraceOptions.get
  let opts := Lean.Options.empty.setBool `trace.Meta true
  let flag := Lean.checkTraceOption s opts `Meta.z12732Child
  Lean.logInfo m!"Inherited trace child = {flag}"
set_option trace.Meta.z12732Child true
#check Nat
""",
}


def capture(root, module):
    path = root / f"{module}.lean"
    build = subprocess.run(["lake", "build", module], cwd=root, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    headers = [line for line in build.stdout.splitlines()
               if re.match(rf"^(info|error|warning): {module}\.lean:\d+:\d+:", line)]
    if not headers:
        raise RuntimeError(build.stdout)
    with Client(root) as client:
        diagnostics = client.edit(path, path.read_text(), 1)
        worker = client.last["worker"]
    return {"module": module, "lake_exit": build.returncode, "lake_messages": headers,
            "watchdog_exit": client.proc.returncode,
            "project_libraries": worker["project_libraries"] if worker else None,
            "verified_files": worker["verified_files"] if worker else None,
            "lsp": [{"line": d["range"]["start"]["line"] + 1, "severity": d["severity"],
                     "message": d["message"]} for d in diagnostics]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use a new report file")
    setup(args.bin)
    result = {}
    with tempfile.TemporaryDirectory(prefix="extra-options-") as tmp:
        base = Path(tmp).resolve()
        os.environ.update(LAKE_CACHE_DIR=str(base / "cache"), TMPDIR=str(base))
        result["lean"] = run(base, "lean", "--version").strip()
        result["lake"] = run(base, "lake", "--version").strip()
        for mode in ("ir", "native"):
            root = base / mode
            root.mkdir()
            (root / "lakefile.toml").write_text(
                'name = "extraoptions"\n'
                f'precompileModules = {str(mode == "native").lower()}\n'
                '[[lean_lib]]\nname = "Extra"\n'
                f'roots = {json.dumps(list(SOURCES))}\n')
            for name, src in SOURCES.items():
                (root / f"{name}.lean").write_text(src)
            run(root, "lake", "build", "PProvider", "TBridge")
            result[mode] = [capture(root, m) for m in ("PUse", "TUse")]
        text = json.dumps(result, indent=2, ensure_ascii=False).replace(str(base), "<project>")
    with args.out.open("x", encoding="utf-8") as f:
        f.write(text + "\n")


if __name__ == "__main__":
    main()
