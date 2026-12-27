"""Offline cross-check for source-only review archives. Never extract or run members."""

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import posixpath
import re
import stat
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile


APACHE_SHA = "8b28515ffffc5c0fe2807d8ae3735b00b324d9b7ce807dd63ff6ac8922fbce7e"
INDEX = "SHA256SUMS"
# Split sample strings so the checker itself can be distributed and scanned.
PRIVATE = re.compile(
    r"(?i)/mnt/[a-z]/|(?<![a-z0-9_])[a-z]:[\\/](?!/)|/Users" r"/|/home" r"/|"
    r"/tmp/" r"lean4-12732|codex:" r"//|[\\/]\.codex[\\/]|gh[pousr]_[0-9a-z]{20,}|"
    r"github_" r"pat_|BEGIN [A-Z ]*PRIVATE KEY|https?://[^\s/]+:[^\s/]+@"
)
LOCAL = re.compile(r"\]\(([^\s)]+)(?: +\"[^\"]*\")?\)")


def require(test, message):
    if not test:
        raise ValueError(message)


def members(stream):
    files = {}
    seen = set()
    with ZipFile(stream) as archive:
        for item in archive.infolist():
            path = item.filename
            require(item.orig_filename == path and path == posixpath.normpath(path)
                    and not path.startswith(("/", "../")) and path not in (".", "..")
                    and not re.search(r"[\\:\x00-\x1f]", path), f"unsafe name {path!r}")
            require(path.casefold() not in seen, f"duplicate filename {path!r}")
            seen.add(path.casefold())
            mode = item.external_attr >> 16
            require(stat.S_IFMT(mode) in (0, stat.S_IFREG), f"non-file {path}")
            require(not re.search(r"(?i)(?:^|/)(?:\.git|\.lake|__pycache__|"
                                  r"Issue-comment\.md|SESSION\.md)(?:/|$)|"
                                  r"\.(?:exe|so|o|a|zip|pyc|olean|dll)$", path),
                    f"unexpected archive member {path}")
            files[path] = archive.read(item)
    return files


def validate(files):
    require(INDEX in files and "README.md" in files, "missing index or README")
    indexed = set()
    for line in files[INDEX].decode("utf8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64}) [ *](.+)", line)
        require(match, "malformed SHA256SUMS line")
        expected, path = match.groups()
        require(path in files and path != INDEX and path not in indexed, f"bad index entry {path}")
        require(sha256(files[path]).hexdigest() == expected, f"wrong digest {path}")
        indexed.add(path)
    missing = set(files) - indexed - {INDEX}
    require(not missing, f"unindexed files {sorted(missing)}")
    links = 0
    for path, data in files.items():
        s = data.decode("utf8")
        require("\0" not in s and not PRIVATE.search(s), f"private reference or binary in {path}")
        if not path.endswith(".md"):
            continue
        for target in LOCAL.findall(s):
            url = urlsplit(target)
            if url.scheme in ("https", "http") and url.netloc:
                continue
            require(not url.netloc and not url.scheme, f"unsupported link in {path}")
            if not url.path:
                continue
            key = posixpath.normpath(posixpath.join(posixpath.dirname(path), unquote(url.path)))
            require(key in files, f"missing link target {key} from {path}")
            links += 1
    return links


def inspect(path, source):
    blob = path.read_bytes()
    files = members(BytesIO(blob))
    links = validate(files)
    require("LICENSE" in files and b"MIT License" in files["LICENSE"], "missing MIT text")
    if "Lean-LICENSE" in files or any(p.endswith(".patch") for p in files):
        require(sha256(files.get("Lean-LICENSE", b"")).hexdigest() == APACHE_SHA,
                "expected exact upstream Lean-LICENSE")
    if source:
        for name, data in files.items():
            if name == INDEX:
                continue
            choices = [source / name]
            if name == "README.md":
                choices.append(source / "Stock.md")
            require(any(p.is_file() and p.read_bytes() == data for p in choices),
                    f"no byte-identical source for {name}")
    print(path.name, sha256(blob).hexdigest(), len(files), "files", links, "local links")
    return files


def self_test():
    def archive(files):
        buf = BytesIO()
        with ZipFile(buf, "w") as out:
            for name, data in files.items():
                out.writestr(name, data)
        buf.seek(0)
        return members(buf)

    def indexed(files):
        hashes = "".join(f"{sha256(data).hexdigest()}  {name}\n" for name, data in files.items())
        return {**files, INDEX: hashes.encode()}

    valid = {"README.md": b"[Test](src/Example.lean)", "src/Example.lean": b"#check Nat\n",
             "check_archives.py": Path(__file__).read_bytes()}
    require(validate(archive(indexed(valid))) == 1, "positive control failed")
    invalid = [
        indexed(valid) | {"README.md": b"tampered"},
        indexed(valid) | {"extra.py": b""},
        indexed(valid) | {INDEX: indexed(valid)[INDEX] * 2},
        indexed(valid | {"README.md": b"[Missing](absent.py)"}),
        indexed(valid | {"private.txt": b"/mnt/" b"e/private"}),
        indexed(valid | {"../outside": b""}),
        indexed(valid | {"readme.md": b""}),
        indexed(valid | {"bin/example.olean": b""}),
    ]
    for i, case in enumerate(invalid):
        try:
            validate(archive(case))
        except ValueError:
            continue
        raise ValueError(f"negative control {i} unexpectedly accepted")
    print("self-test passed, 1 valid archive and", len(invalid), "rejections")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--source", type=Path, help="also match archive files against the project tree")
    parser.add_argument("archives", nargs="*", type=Path)
    args = parser.parse_args()
    if args.self_test:
        self_test()
    if not args.archives and not args.self_test:
        parser.error("provide an archive or --self-test")
    checked = [inspect(p, args.source) for p in args.archives]
    for i, first in enumerate(checked):
        for second in checked[i+1:]:
            shared = set(first) & set(second) - {INDEX, "README.md"}
            differences = sorted(n for n in shared if first[n] != second[n])
            require(not differences, f"different shared files {differences}")
            print(len(shared), "shared files byte-identical")
