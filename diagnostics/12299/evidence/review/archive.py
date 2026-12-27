"""Independently read a locally assembled text-only review ZIP. Never execute its members."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path, PurePosixPath
import argparse
import posixpath
import re
import stat
from urllib.parse import unquote
from zipfile import ZipFile


def check_name(name):
    path = PurePosixPath(name)
    if (not name or name != path.as_posix() or path.is_absolute()
            or set(path.parts) & {"..", ".", ".git", "__pycache__"}
            or re.search(r"[\\:\x00-\x1f]", name)
            or path.suffix in {".olean", ".dll", ".so", ".zip", ".pyc"}):
        raise ValueError(f"unexpected path {name!r}")


def inventory(content):
    with ZipFile(BytesIO(content)) as z:
        names = [i.filename for i in z.infolist()]
        if len(set(n.casefold() for n in names)) != len(names):
            raise ValueError("repeated name")
        for i in z.infolist():
            check_name(i.filename)
            if i.is_dir() or stat.S_ISLNK(i.external_attr >> 16):
                raise ValueError("unexpected non-file")
        return {n: z.read(n) for n in names}


def verify(files):
    for name in files:
        check_name(name)
    if not {"SHA256SUMS", "LICENSE", "README.md"} <= files.keys():
        raise ValueError("missing entry point")
    actual = {name: sha256(value).hexdigest() for name, value in files.items()
              if name != "SHA256SUMS"}
    declared = {}
    for line in files["SHA256SUMS"].decode().splitlines():
        match = re.fullmatch(r"([a-f0-9]{64}) [ *](.+)", line)
        if not match:
            raise ValueError("malformed manifest")
        digest, name = match.groups()
        if name in declared:
            raise ValueError("duplicate manifest entry")
        declared[name] = digest
    if declared != actual:
        raise ValueError("incorrect inventory or digest")
    count = 0
    for name, blob in files.items():
        text = blob.decode("utf8")
        if re.search(r"(?i)(?:[/](?:mnt/[a-z]|home|users|tmp)[/]|\b[a-z]:[\\/](?!/)"
                     r"|codex:[/]{2}|\.codex[/]|github[_]pat[_]|gh[p]_[a-z0-9]+"
                     r"|BEGIN [A-Z ]*PRIVATE KEY|\x00)", text):
            raise ValueError(f"check for local information in {name}")
        if name.lower().endswith(".md"):
            for target in re.findall(r"\]\(([^)]+)\)", text):
                if target.startswith(("https://", "http://", "#", "mailto:")):
                    continue
                path = unquote(target.split("#", 1)[0])
                link = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
                if link not in files and not any(f.startswith(link + "/") for f in files):
                    raise ValueError(f"unresolved local link in {name} to {target}")
                count += 1
    return count


def audit(path):
    content = path.read_bytes()
    files = inventory(content)
    count = verify(files)
    # Mutations affect in-memory copies only.
    for wrong in ({**files, "README.md": files["README.md"] + b"!"},
                  {**files, "extra.lean": b""},
                  {k: v for k, v in files.items() if k != "LICENSE"},
                  {**files, "SHA256SUMS": files["SHA256SUMS"] * 2}):
        try:
            verify(wrong)
        except ValueError:
            continue
        raise ValueError("accepted an invalid inventory")
    print(path.name, sha256(content).hexdigest(), f"files={len(files)}",
          f"local_links={count}", "mutations_rejected=4/4")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+")
    for archive in parser.parse_args().paths:
        audit(archive)
