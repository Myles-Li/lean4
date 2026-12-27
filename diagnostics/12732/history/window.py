"""Replay the three-module example and controls in the nightlies bracketing #10726."""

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
sys.path[:0] = [str(ROOT / "server"), str(ROOT / "lake")]
from lsp import Client
from cases import CASES, DEPENDENCIES


REVISIONS = {
    "nightly-2025-10-15": "746206c5e6b5157aaf8548d4bca72bd1eb474bc8",
    "nightly-2025-10-16": "effde06296ad42809aafe9d3667f4e6e46c6442f",
}
BASE = {k: DEPENDENCIES[k] for k in ("Foo", "Bar", "Pub")}
TESTS = {k: CASES[k] for k in (
    "Baz", "Meta", "Direct", "ViaPublic", "PrivateCheck", "MetaCheck",
    "DirectCheck", "PublicCheck", "Missing", "Builtin",
)}
CONFIG = (
    'name = "window12732"\nprecompileModules = false\n\n'
    '[[lean_lib]]\nname = "Fixture"\n'
    f'roots = {json.dumps([*BASE, *TESTS])}\n'
    'leanOptions = { experimental.module = true }\n'
)


def run(root, *args, must_succeed=True):
    p = subprocess.run(args, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=120)
    if p.returncode and must_succeed:
        raise RuntimeError(f"{args} exited {p.returncode}\n{p.stdout}")
    return {"command": args, "exit": p.returncode, "output": p.stdout}


def project(root):
    root.mkdir()
    (root / "lakefile.toml").write_bytes(CONFIG.encode())
    for name, source in {**BASE, **TESTS}.items():
        (root / f"{name}.lean").write_bytes(source.encode())
    return run(root, "lake", "build", *BASE)


def replay(work, bin_dir, tag):
    prefix = bin_dir.parent
    for key in tuple(os.environ):
        if key.startswith(("LEAN_", "ELAN_", "LAKE_")) or key in {
            "LEAN", "LAKE", "LD_LIBRARY_PATH", "LD_PRELOAD", "CC", "AR"
        }:
            os.environ.pop(key, None)
    os.environ.update(PATH=str(bin_dir) + os.pathsep + os.environ["PATH"],
                      LEAN_NUM_THREADS="2", LEAN_SYSROOT=str(prefix),
                      TMPDIR=str(work), LAKE_CACHE_DIR=str(work / "cache"), NO_COLOR="1")
    lean = run(work, "lean", "--version")["output"].strip()
    print(lean, flush=True)
    if REVISIONS[tag][:12] not in lean:
        raise RuntimeError(f"Expected {REVISIONS[tag]} for {tag}")
    report = {
        "system": f"{platform.system()} {platform.machine()}",
        "cpus": sorted(os.sched_getaffinity(0)),
        "LEAN_NUM_THREADS": os.environ["LEAN_NUM_THREADS"],
        "tag": tag, "revision": REVISIONS[tag], "lean": lean,
        "lake": run(work, "lake", "--version")["output"].strip(),
        "lakefile.toml": CONFIG, "base": BASE, "cases": TESTS,
        "prepare": {}, "builds": {}, "launcher": ["lake", "serve"], "servers": {},
    }
    for mode in ("builds", "servers"):
        root = work / mode
        report["prepare"][mode] = project(root)
        for name, source in TESTS.items():
            path = Path(f"{name}.lean")
            raw = (root / path).read_bytes()
            if raw != source.encode():
                raise RuntimeError(f"File contents changed at {path}")
            if mode == "builds":
                record = run(root, "lake", "build", name, must_succeed=False)
                print(mode, name, record["exit"], flush=True)
            else:
                with Client(root, via_lake=True) as client:
                    diagnostics = client.edit(path, raw.decode(), 1)
                    if any(d.get("severity") not in (1, 2, 3, 4) for d in diagnostics):
                        raise RuntimeError(f"Unexpected diagnostic for {name}: {diagnostics}")
                    print(mode, name, [d["message"] for d in diagnostics], flush=True)
                if "falling back" in client.stderr:
                    raise RuntimeError(client.stderr)
                record = {**client.last, "exit": client.proc.returncode, "stderr": client.stderr}
            record["sha256"] = hashlib.sha256(raw).hexdigest()
            report[mode][name] = record
    data = json.dumps(report, ensure_ascii=False, indent=2)
    return data.replace(work.as_uri(), "file:///PROJECT").replace(
        str(work), "<project>").replace(str(prefix), "<prefix>")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", required=True, type=Path)
    parser.add_argument("--tag", required=True, choices=REVISIONS)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use a new output path")
    if not all((args.bin / name).is_file() for name in ("lean", "lake")):
        parser.error("--bin must contain the selected lean and lake")
    with tempfile.TemporaryDirectory(prefix="window12732-") as tmp:
        data = replay(Path(tmp).resolve(), args.bin.resolve(), args.tag)
    with args.out.open("x", encoding="utf-8") as file:
        file.write(data + "\n")


if __name__ == "__main__":
    main()
