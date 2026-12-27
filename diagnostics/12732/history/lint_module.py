"""Exercise an unchanged upstream linter with a new private bridge and four consumers."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
from lsp import Client


REVISION = "10a199ed5bdc1a997d2c8f9775cda8db49d1159e"
FIXTURE = "tests/lake/tests/builtin-lint-module"
ORIGINAL = {
    "Clean.lean": "9a0b971aeb306e82fa79ded44b21da2dc136deaaf141bda11085cfa578ca3b82",
    "Linters.lean": "8bb89ad9d7b679c6cdbd5bc26fed9687f516e29d2545614a1f05c582f3067920",
    "Main.lean": "2ed4349fcb8e5f0bf70f20706536faa2be134b8f842bc31069fddcf3320e957a",
    "lakefile.toml": "e4ac6650a2791c3573b39bb5f99504da058696e0b664912fd063e4832806f16c",
}
IMPORTS = {
    "ViaPrivate": "import Bridge",
    "ViaMeta": "meta import Bridge",
    "Direct": "import Linters",
    "ViaPublic": "import Main",
}
ADDITIONS = {"Bridge.lean": "module\nimport Linters\n"}
for name, edge in IMPORTS.items():
    ADDITIONS[f"{name}.lean"] = f"module\n{edge}\nset_option linter.dummyMarker false\n#check Nat\n"
CONFIG = "".join(f'\n[[lean_lib]]\nname = "{name}"\n' for name in ("Bridge", *IMPORTS))


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(root, *cmd, required=False):
    p = subprocess.run(cmd, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=120, text=True)
    if required and p.returncode:
        raise RuntimeError(f"{cmd} exited {p.returncode}\n{p.stdout}")
    return {"command": cmd, "exit": p.returncode, "output": p.stdout}


def setup(root, fixture):
    root.mkdir()
    for path, sha in ORIGINAL.items():
        if digest(fixture / path) != sha:
            raise RuntimeError(f"Unexpected upstream input {path}")
        (root / path).write_bytes((fixture / path).read_bytes())
    with (root / "lakefile.toml").open("ab") as config:
        config.write(CONFIG.encode())
    for path, content in ADDITIONS.items():
        (root / path).write_bytes(content.encode())
    return run(root, "lake", "build", "Clean", "Main", "Linters", "Bridge", required=True)


def replay(work, args):
    prefix = args.bin.resolve().parent
    for key in tuple(os.environ):
        if key.startswith(("LEAN_", "LAKE_", "ELAN_")) or key in {
            "LEAN", "LAKE", "LD_PRELOAD", "LD_LIBRARY_PATH", "CC", "AR"
        }:
            os.environ.pop(key)
    os.environ.update(PATH=str(prefix / "bin") + os.pathsep + os.environ["PATH"],
                      LEAN_SYSROOT=str(prefix), LEAN_NUM_THREADS="2", NO_COLOR="1",
                      TMPDIR=str(work), LAKE_CACHE_DIR=str(work / "cache"))
    report = {
        "revision": REVISION, "fixture": FIXTURE, "upstream_sha256": ORIGINAL,
        "additional_files": ADDITIONS, "lakefile_append": CONFIG,
        "system": f"{platform.system()} {platform.machine()}",
        "cpus": sorted(os.sched_getaffinity(0)), "LEAN_NUM_THREADS": "2",
        "tools": {x: run(work, x, "--version", required=True)["output"].strip()
                  for x in ("lean", "lake")},
        "tool_sha256": {x: digest(prefix / x) for x in (
            "bin/lean", "bin/lake", "lib/lean/libleanshared.so", "lib/lean/Lean/Compiler/InitAttr.olean",
            "lib/lean/Lean/Data/Options.olean")},
        "candidate_sha256": digest(args.patch) if args.patch else None,
        "prepare": {}, "lint": {}, "builds": {}, "launcher": ["lake", "serve"], "servers": {},
    }
    for mode in ("builds", "servers"):
        root = work / mode
        report["prepare"][mode] = setup(root, args.source / FIXTURE)
        if mode == "builds":
            for target in ("Clean", "Main"):
                report["lint"][target] = run(root, "lake", "lint", "--builtin-only", target)
        for name in IMPORTS:
            path = Path(f"{name}.lean")
            raw = (root / path).read_bytes()
            if raw != ADDITIONS[path.name].encode():
                raise RuntimeError(f"Changed input {path}")
            if mode == "builds":
                record = run(root, "lake", "build", name)
                print(mode, name, record["exit"], flush=True)
            else:
                with Client(root, via_lake=True) as client:
                    diags = client.edit(path, raw.decode(), 1)
                    print(mode, name, [d["message"] for d in diags], flush=True)
                record = {**client.last, "exit": client.proc.returncode, "stderr": client.stderr}
            record["sha256"] = hashlib.sha256(raw).hexdigest()
            report[mode][name] = record
    return json.dumps(report, ensure_ascii=False, indent=2).replace(
        work.as_uri(), "file:///PROJECT").replace(str(work), "<project>").replace(str(prefix), "<prefix>")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--patch", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or not all((args.bin / x).is_file() for x in ("lean", "lake")):
        parser.error("Supply a Lean bin directory and a fresh output path")
    with tempfile.TemporaryDirectory(prefix="lint-module-") as work:
        data = replay(Path(work).resolve(), args)
    with args.out.open("x", encoding="utf8") as f:
        f.write(data + "\n")


if __name__ == "__main__":
    main()
