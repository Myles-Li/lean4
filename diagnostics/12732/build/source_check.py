"""Check the patch against the pinned archive and both measured source trees."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PIN = "10a199ed5bdc1a997d2c8f9775cda8db49d1159e"
TAR = "923c76b9b8c642d1021b5301f998ce38e59398852b01c692961aadb2099676bf"

def check(ok, message):
    if not ok:
        raise ValueError(message)

def compare(archive, base, patched):
    patch = ROOT / "fix/lean-12732.patch"
    check(sha256(archive.read_bytes()).hexdigest() == TAR, "archive SHA")
    check(sha256(patch.read_bytes()).hexdigest() == patched["patch"], "patch SHA")
    names = re.findall(r"^\+\+\+ b/(src/[a-zA-Z0-9_/]+\.(?:cpp|lean))$",patch.read_text(),re.M)
    check(len(names)==12 and set(names)==base["source"].keys()==patched["source"].keys(), "paths")
    with tempfile.TemporaryDirectory(prefix="sources12732-") as tmp:
        work = Path(tmp)
        with tarfile.open(archive) as tf:
            for name in names:
                entry = tf.getmember("lean4-"+PIN+"/"+name)
                check(entry.isfile(), name)
                data = tf.extractfile(entry).read()
                check(sha256(data).hexdigest() == base["source"][name], "stock "+name)
                (work/name).parent.mkdir(parents=True,exist_ok=True)
                (work/name).write_bytes(data)
        subprocess.run(["git","apply","--check","--whitespace=error",patch],cwd=work,check=True)
        subprocess.run(["git","apply","--whitespace=error",patch],cwd=work,check=True)
        for name in names:
            check(sha256((work/name).read_bytes()).hexdigest() == patched["source"][name], name)
    print("Pinned archive and 12 stock and 12 modified source digests verified.")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    a = p.parse_args()
    compare(a.archive, *(json.loads((ROOT/"evidence"/s/"receipt.json").read_bytes())
                         for s in ("base","patched")))
