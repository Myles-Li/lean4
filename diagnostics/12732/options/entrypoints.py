"""Check built-in users of option declarations and raw lookup controls.

SPDX-License-Identifier: MIT
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from probe import Client, run, setup

KEY = "tactic.simp.user.z12732"
DEPS = {
    "CProvider": """module
public import Lean
/-- Configuration probe for issue 12732. -/
public meta register_option tactic.simp.user.z12732 : Bool := {
  defValue := false, descr := "probe"
}
""",
    "CBridge": "module\nimport CProvider\n",
}
IMPORTS = {
    "CIndirect": "import CBridge",
    "CMeta": "meta import CBridge",
    "CDirect": "import CProvider",
    "CAbsent": "",
}
BODY = """
run_cmd do
  let opts ← Lean.getOptions
  Lean.logInfo m!"Weak present = {opts.contains `tactic.simp.user.z12732}"
run_cmd do
  let decls ← Lean.getOptionDecls
  Lean.logInfo m!"Raw registration = {decls.contains `tactic.simp.user.z12732}"
#eval show IO String from do return if (← Lean.getOptionDecls).contains `tactic.simp.user.z12732 then "eval-present" else "eval-absent"
run_cmd Lean.Elab.Command.modifyScope fun s =>
  { s with opts := s.opts.setBool `tactic.simp.user.z12732 true }
#where

example : True := by simp +user.z12732
example : True := by
  dsimp -failIfUnchanged +user.z12732

set_option doc.verso true
/-- See {option}`tactic.simp.user.z12732`. -/
def docName12732 := true
/-- See {option}`set_option tactic.simp.user.z12732 true`. -/
def docSetting12732 := true
/--
{set_option tactic.simp.user.z12732 true}

Check a command inside a comment.
-/
def docCommand12732 := true
#check Nat
"""


def capture(root, name):
    path = root / f"{name}.lean"
    r = subprocess.run(["lake", "build", name], cwd=root, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=180)
    if r.returncode not in (0, 1):
        raise RuntimeError(r.stdout)
    messages = []
    for line in r.stdout.splitlines():
        m = re.match(rf"^(info|error|warning): {name}\.lean:(\d+):(\d+): (.*)$", line)
        if m:
            messages.append({"line": int(m[2]), "severity": {"info": 3, "error": 1, "warning": 2}[m[1]],
                             "message": m[4]})
        elif messages and line.startswith(("set_option ", "-- set_option ")):
            messages[-1]["message"] += "\n" + line
    if not messages:
        raise RuntimeError(r.stdout)
    weak = subprocess.run(["lake", "env", "lean", f"-Dweak.{KEY}=true", path.name], cwd=root,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=180)
    weak_msg = [s for s in weak.stdout.splitlines() if s.startswith("Weak present = ")]
    if len(weak_msg) != 1:
        raise RuntimeError(weak.stdout)
    strong = subprocess.run(["lake", "env", "lean", f"-D{KEY}=true", path.name], cwd=root,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=180)
    strong_msg = [s for s in strong.stdout.splitlines()
                  if s.startswith("Weak present = ") or "unknown configuration option" in s]
    if len(strong_msg) != 1:
        raise RuntimeError(strong.stdout)
    with Client(root) as client:
        diagnostics = client.edit(path, path.read_text(), 1)
        worker = client.last["worker"]
    return {"module": name, "import": IMPORTS[name], "lake_exit": r.returncode,
            "cli_weak_exit": weak.returncode, "cli_weak": weak_msg[0],
            "cli_strict_exit": strong.returncode, "cli_strict": strong_msg[0],
            "watchdog_exit": client.proc.returncode, "lake": messages,
            "verified_files": worker["verified_files"] if worker else None,
            "lsp": [{"line": d["range"]["start"]["line"] + 1, "severity": d["severity"],
                     "message": d["message"]} for d in diagnostics]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bin", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.exists():
        p.error("Use a new report file")
    setup(args.bin)
    with tempfile.TemporaryDirectory(prefix="entrypoints-") as tmp:
        root = Path(tmp).resolve()
        os.environ.update(LAKE_CACHE_DIR=str(root / "cache"), TMPDIR=str(root))
        (root / "lakefile.toml").write_text(
            'name = "entrypoints"\n'
            'precompileModules = false\n'
            '[[lean_lib]]\nname = "Fixture"\n'
            f'roots = {json.dumps(list(DEPS) + list(IMPORTS))}\n'
            f'leanOptions.weak.{KEY} = "true"\n')
        for name, src in DEPS.items():
            (root / f"{name}.lean").write_text(src)
        for name, imports in IMPORTS.items():
            (root / f"{name}.lean").write_text(f"module\nimport Lean\n{imports}\n" + BODY)
        result = {"lean": run(root, "lean", "--version").strip(),
                  "lake": run(root, "lake", "--version").strip(),
                  "sources": {f.name: sha256(f.read_bytes()).hexdigest() for f in sorted(root.glob("*"))
                              if f.is_file()}}
        run(root, "lake", "build", "CBridge")
        result["cases"] = [capture(root, mod) for mod in IMPORTS]
        text = json.dumps(result, indent=2, ensure_ascii=False).replace(str(root), "<project>")
    with args.out.open("x", encoding="utf-8") as f:
        f.write(text + "\n")


if __name__ == "__main__":
    main()
