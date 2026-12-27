"""Read-only check against public upstream Git objects, with no local checkout."""

import hashlib
import sys
from urllib.request import Request, urlopen


REVISIONS = [
    ("lean4", "83e54b65b65d1d3ce31d99d820a7bd5f3e219295"),
    ("lean4-nightly", "87ec768a509c45987a7d73258da0cc1ef047925c"),
    ("lean4", "10a199ed5bdc1a997d2c8f9775cda8db49d1159e"),
]

# The first two commits have identical contents for each listed file.
BLOBS = {
    "Environment": (
        "91281eedfdeaaff9460ad1898e7763c66c73b41d",
        "3b29f661f4501be869e6c6a0b9c046105c7f8547",
    ),
    "Compiler/InitAttr": (
        "d49ae8f9a21779937b43e5e2e90de118159f7031",
        "fbe951052dad2445d22d2a1378456dfc2c116708",
    ),
    "Data/Options": (
        "7b526eddba8e8f94c45bdb27f45260e70ba80450",
        "38c41cc6485e32165789046c88ff33526fb4a9dc",
    ),
    "Elab/SetOption": (
        "45504ed6166bf46289ddb59861f6f4a7221d63b8",
        "5358a52bbdd806cd46581f2f0df008172b915f6d",
    ),
}


def main():
    for name, (reported, baseline) in BLOBS.items():
        for (repo, rev), expected in zip(REVISIONS, (reported, reported, baseline)):
            path = f"src/Lean/{name}.lean"
            url = f"https://raw.githubusercontent.com/leanprover/{repo}/{rev}/{path}"
            with urlopen(Request(url, headers={"User-Agent": "Lean-source-check"}), timeout=45) as response:
                source = response.read()
            blob = b"blob %d\x00" % len(source) + source
            actual = hashlib.sha1(blob, usedforsecurity=False).hexdigest()
            if actual != expected:
                sys.exit(f"Mismatch at {url}. Expected {expected}, got {actual}.")
            print(f"{rev[:12]} {actual} {path}")


if __name__ == "__main__":
    main()
