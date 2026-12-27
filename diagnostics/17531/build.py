"""Compile the same frontend with stock and patched native implementations."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
MODULE = Path("Lean/Meta/Tactic/TryThis.lean")
ORIGINAL = "4ad9d0d57a0fa6f95a52334c4ef37399a6304395961f87f44d174c286a5bc775"


def digest(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def build(root, out):
    src = root / "src/lean" / MODULE
    if digest(src) != ORIGINAL:
        raise ValueError("Unexpected TryThis.lean. Check the pinned distribution.")
    out.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, LEAN_PATH="", LEAN_NUM_THREADS="1", TMPDIR=str(out),
               PATH=str(root / "bin") + os.pathsep + os.environ["PATH"])

    def cmd(*args, cwd=out):
        print("+", cwd.name, *args, flush=True)
        subprocess.run(args, cwd=cwd, env=env, check=True)

    cmd("lean", "--version")
    shutil.copyfile(HERE / "Frontend.lean", out / "Frontend.lean")
    shutil.copyfile(HERE / "TryThis.patch", out / "TryThis.patch")
    print("patch", digest(out / "TryThis.patch"), flush=True)
    cmd("lean", "-j1", "-c", "Frontend.c", "Frontend.lean")
    cmd("leanc", "-O3", "-c", "Frontend.c", "-o", "Frontend.o")
    for variant in ("stock", "fixed"):
        work = out / variant
        (work / MODULE.parent).mkdir(parents=True)
        shutil.copyfile(src, work / MODULE)
        if variant == "fixed":
            cmd("git", "apply", "-p2", "--check", "../TryThis.patch", cwd=work)
            cmd("git", "apply", "-p2", "../TryThis.patch", cwd=work)
            if digest(work / MODULE) == ORIGINAL:
                raise ValueError("patch did not change module")
        cmd("lean", "-j1", "-c", "TryThis.c", "-o", MODULE.with_suffix(".olean"), MODULE, cwd=work)
        cmd("leanc", "-O3", "-DLEAN_EXPORTING", "-c", "TryThis.c", "-o", "TryThis.o", cwd=work)
        cmd("leanc", "-rdynamic", "-Wl,--threads=1", "../Frontend.o", "TryThis.o",
            "-o", "driver", cwd=work)
        # Lean resolves each package within a single search path entry.
        for folder in reversed(MODULE.parents):
            for sibling in (root / "lib/lean" / folder).iterdir():
                name = sibling.name
                link = work / folder / name
                if folder == MODULE.parent and name.startswith("TryThis."):
                    continue
                if not link.exists():
                    link.symlink_to(sibling)
        for rel in (MODULE, MODULE.with_suffix(".olean"), "TryThis.o", "driver"):
            print(variant, rel, digest(work / rel), flush=True)


if __name__ == "__main__":
    build(*(Path(p).resolve() for p in sys.argv[1:]))
