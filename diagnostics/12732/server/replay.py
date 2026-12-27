"""Replay the shared fixtures against fresh Lean servers and an edited buffer."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

from lsp import Client

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lake"))
from cases import CASES, DEPENDENCIES, MODES, write_project

# Alternate header changes with body-only changes. Return to the initial text.
EDIT_SEQUENCE = (
    "Baz", "PrivateBadValue", "PrivateCheck", "Baz",
    "Direct", "Missing", "Direct", "Meta", "MetaCheck", "Meta",
    "Baz", "Builtin", "PrivateLocal", "ViaPublic", "Baz",
)


def digest(path):
    h = sha256()
    with path.open("rb") as f:
        for data in iter(lambda: f.read(1024 * 1024), b""):
            h.update(data)
    return h.hexdigest()


def command(root, args):
    p = subprocess.run(args, cwd=root, text=True, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=180)
    if p.returncode:
        raise RuntimeError(f"{args}: exit {p.returncode}\n{p.stdout}")
    return p.stdout.strip()


def observe(client, root, mode, module, version, file_module):
    source = (root / (module + ".lean")).read_bytes()
    if source != CASES[module].encode():
        raise RuntimeError(f"Input changed for {module}")
    diagnostics = client.edit(Path(file_module + ".lean"), source.decode(), version)
    errors = []
    for d in diagnostics:
        if d.get("severity") not in (1, 2, 3, 4):
            raise ValueError(f"Unknown diagnostic severity: {d}")
        if d["severity"] == 1:
            pos = d["range"]["start"]
            errors.append(dict(line=pos["line"] + 1, column=pos["character"],
                               message=d["message"].splitlines()[0]))
    print(mode, file_module, f"v{version}", module, errors, flush=True)
    return dict(mode=mode, module=module, sha256=sha256(source).hexdigest(),
                version=version, errors=errors, **client.last)


def session(root, mode, names, via_lake):
    start = time.monotonic()
    with Client(root, via_lake=via_lake) as client:
        rows = [observe(client, root, mode, name, i, names[0])
                for i, name in enumerate(names, 1)]
    return rows, dict(watchdog=client.watchdog, exit=client.proc.returncode,
                      stderr=client.stderr, seconds=round(time.monotonic() - start, 4))


def replay(work, args):
    bin_dir = args.bin.absolute()
    prefix = bin_dir.parent
    files = ("bin/lean", "bin/lake", "lib/lean/libleanshared.so", "lib/lean/libLake_shared.so")
    if not all((prefix / rel).is_file() for rel in files[:2]):
        raise ValueError("--bin must contain lean and lake")
    for key in ("LEAN_PATH", "LEAN_SRC_PATH", "LEAN", "LAKE", "LEAN_GITHASH",
                "ELAN_TOOLCHAIN", "LAKE_HOME", "LAKE_OVERRIDE_LEAN", "LEAN_WORKER_PATH",
                "LAKE_ARTIFACT_CACHE", "LAKE_RESTORE_ARTIFACTS", "LAKE_PKG_URL_MAP",
                "LD_PRELOAD", "LD_LIBRARY_PATH", "LEAN_CC", "LEAN_AR", "CC", "AR",
                "CPATH", "C_INCLUDE_PATH", "LIBRARY_PATH", "COMPILER_PATH",
                "GCC_EXEC_PREFIX", "LD_AUDIT", "LD_RUN_PATH"):
        os.environ.pop(key, None)
    os.environ.update(PATH=str(bin_dir) + os.pathsep + os.defpath,
                      LEAN_SYSROOT=str(prefix), LEAN_NUM_THREADS="2", NO_COLOR="1",
                      LAKE_CACHE_DIR=str(work / "cache"), TMPDIR=str(work))
    report = dict(
        platform=f"{platform.system()} {platform.machine()}",
        launcher=["lake", "serve"] if args.lake_serve else ["lean", "--server"],
        toolchain={f: digest(prefix / f) for f in files if (prefix / f).is_file()},
        lean=command(work, ["lean", "--version"]),
        lake=command(work, ["lake", "--version"]),
        dependencies={}, configs={}, prepare={}, results=[], edits=[], sessions=[],
    )
    print(report["lean"], report["lake"], sep="\n", flush=True)
    for mode in args.modes:
        root = work / mode
        write_project(root, mode)
        report["configs"][mode] = digest(root / "lakefile.toml")
        deps = {m: digest(root / f"{m}.lean") for m in DEPENDENCIES}
        if report["dependencies"] and report["dependencies"] != deps:
            raise RuntimeError("Dependency contents differ between modes")
        report["dependencies"] = deps
        cmd = ["lake", "build", *DEPENDENCIES]
        report["prepare"][mode] = dict(command=cmd, exit=0, output=command(root, cmd))
        for name in args.modules:
            rows, receipt = session(root, mode, [name], args.lake_serve)
            report["results"].extend(rows)
            report["sessions"].append(receipt)
        if not args.no_edits:
            rows, receipt = session(root, mode, EDIT_SEQUENCE, args.lake_serve)
            report["edits"].extend(rows)
            report["sessions"].append(receipt)
    # The protocol checks used full real URIs, before this path substitution.
    data = json.dumps(report, ensure_ascii=False, indent=2)
    return data.replace(work.as_uri(), "file:///PROJECT").replace(
        str(work), "<project>").replace(str(prefix), "<prefix>")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", type=Path, required=True, help="toolchain bin directory")
    parser.add_argument("--out", type=Path, required=True, help="new report file")
    parser.add_argument("--modes", choices=MODES, nargs="+", default=MODES)
    parser.add_argument("--modules", choices=CASES, nargs="+", default=list(CASES))
    parser.add_argument("--no-edits", action="store_true")
    parser.add_argument("--lake-serve", action="store_true", help="use the Lake project launcher")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use a new output file")
    with tempfile.TemporaryDirectory(prefix="lsp12732-") as temp:
        data = replay(Path(temp).resolve(), args)
    with args.out.open("x", encoding="utf-8") as f:
        f.write(data + "\n")


if __name__ == "__main__":
    main()
