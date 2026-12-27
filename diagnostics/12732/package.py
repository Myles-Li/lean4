"""Make deterministic text-only ZIPs from reviewed path lists. Run from the study root."""
import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import zipfile

ROOT = Path(__file__).resolve().parent
COMMON = """Attribution.md LICENSE Lean-LICENSE build/LICENSE quick.sh
lake/build.py lake/cases.py server/lsp.py server/replay.py server/verify.py""".split()
def digest(data):
    return hashlib.sha256(data).hexdigest()

def build(kind, files):
    output = ROOT / ("Lean12732-" + kind + ".zip")
    data = {}
    for src in files:
        name = "README.md" if kind == "replay" and src == "Stock.md" else src
        parts = PurePosixPath(src).parts
        if not parts or ".." in parts or any(c.startswith(".") for c in parts):
            raise ValueError(src)
        path = ROOT / src
        if not path.resolve().is_relative_to(ROOT) or path.is_symlink() or name in data:
            raise ValueError(src)
        raw = path.read_bytes()
        if not raw or "\x00" in raw.decode("utf-8"):
            raise ValueError(src)
        data[name] = raw
    data["SHA256SUMS"] = "".join(f"{digest(data[n])}  {n}\n" for n in sorted(data)).encode()
    tmp = output.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w") as archive:
        for name, blob in sorted(data.items()):
            entry = zipfile.ZipInfo(name, (2026,12,28,0,0,0))
            entry.create_system = 3
            entry.external_attr = (0o100755 if name.endswith(".sh") else 0o100644) << 16
            archive.writestr(entry, blob, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    os.replace(tmp, output)
    checksum = digest(output.read_bytes()) + "  " + output.name + "\n"
    output.with_suffix(".zip.sha256").write_bytes(checksum.encode())
    print(checksum.strip(), len(data), "files")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--small-only", action="store_true")
    args = parser.parse_args()
    build("replay", COMMON + ["Stock.md"])
    if not args.small_only:
        build("review", (ROOT / "release-files.txt").read_text().splitlines())
