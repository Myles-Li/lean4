"""Independently check pinned public source files without saving them to disk."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


def fetch(url):
    request = Request(url, headers={"User-Agent": "lean4-12299-source-audit"})
    with urlopen(request, timeout=30) as response:
        return response.read()


def api(repo, path):
    return json.loads(fetch(f"https://api.github.com/repos/{repo}/{path}"))


def check_source(source, file, index):
    path = quote(file["path"])
    prefix = f'{source["repo"]}/{source["commit"]}'
    data = fetch(f"https://raw.githubusercontent.com/{prefix}/{path}")
    digest = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    if digest != file["blob"]:
        raise ValueError(f"Git blob {digest} differs from {file['blob']}")
    lines = data.decode("utf-8").splitlines()
    for segment in file["lines"].split(","):
        bounds = [int(i) for i in segment.split("-")]
        if not 1 <= bounds[0] <= bounds[-1] <= len(lines):
            raise ValueError(f"invalid line reference {segment}")
    if file["path"].startswith("zulip_json/"):
        ids = [[o["id"], o["sender_full_name"]] for o in json.loads(data)]
        if ids != index["zulip"]:
            raise ValueError("Zulip message IDs or authors differ")
    if file["path"] == "lake-manifest.json":
        packages = json.loads(data)["packages"]
        batteries = [p["rev"] for p in packages if p["name"] == "batteries"]
        sources = index["sources"]
        first = source["commit"] == sources["mathlib_before"]["commit"]
        target = "batteries_before_adaptation" if first else "batteries_for_draft"
        if batteries != [sources[target]["commit"]]:
            raise ValueError("unexpected Batteries pin")
    print(f"OK {digest} {file['path']}", flush=True)


def refresh(index):
    # Moving refs are expected to change. Report differences separately.
    for name, src in index["sources"].items():
        if "ref" in src:
            current = api(src["repo"], "git/ref/" + src["ref"])["object"]["sha"]
            yield name, current, src["commit"]
    i, d = index["issue"], index["draft"]
    issue = api(i["repo"], f'issues/{i["number"]}')
    for field in ("state", "comments"):
        yield f"issue {field}", issue[field], i[field]
    yield "issue updated", issue["updated_at"], i["updated"]
    yield "issue labels", sorted(l["name"] for l in issue["labels"]), sorted(i["labels"])
    draft = api(d["repo"], f'pulls/{d["number"]}')
    for field in ("state", "merged", "draft", "review_comments", "comments"):
        yield f"PR {field}", draft[field], d[field]
    yield "PR updated", draft["updated_at"], d["updated"]
    yield "PR head", draft["head"]["sha"], d["head"]
    release = d["release"]
    tag = api(release["repo"], "git/ref/tags/" + release["tag"])
    yield "PR release commit", tag["object"]["sha"], d["head"]
    prev = d["previous"]
    old = api(prev["repo"], "git/ref/tags/" + prev["tag"])
    yield "earlier PR release", old["object"]["sha"], index["sources"]["draft_previous"]["commit"]
    for release in (i["release"], d["march"], prev, d["release"]):
        info = api(release["repo"], "releases/tags/" + release["tag"])
        assets = [a for a in info["assets"] if a["name"] == release["asset"]]
        if len(assets) != 1:
            raise ValueError("expected one Linux release asset")
        yield release["tag"] + " size", assets[0]["size"], release["size"]
        yield release["tag"] + " digest", assets[0]["digest"], "sha256:" + release["sha256"]


def lineage(index):
    # The live PR base ref is a moving target. Check the fixed comparison.
    s, d = index["sources"], index["draft"]
    base = s["march"]["commit"]
    diff = api(d["repo"], f'compare/{base}...{d["head"]}')
    yield "common ancestor", diff["merge_base_commit"]["sha"], base
    yield "first PR commit", diff["commits"][0]["sha"], d["first_commit"]
    yield "first parent", diff["commits"][0]["parents"][0]["sha"], base
    yield "commits ahead", diff["ahead_by"], d["ahead_by"]
    yield "commits behind", diff["behind_by"], d["behind_by"]
    changes = [
        ("draft_12703", "draft_previous", ["src/Init/Data/Array/TakeDrop.lean"]),
        ("batteries_before_adaptation", "batteries_march", ["lean-toolchain"]),
        ("batteries_adaptation", "batteries_before_adaptation",
         ["Batteries/Data/Array/Lemmas.lean", "Batteries/Data/Array/Scan.lean"]),
        ("batteries_for_draft", "batteries_adaptation", ["lean-toolchain"]),
        ("mathlib_after", "mathlib_before", ["lake-manifest.json", "lean-toolchain"]),
    ]
    for child, parent, paths in changes:
        obj = api(s[child]["repo"], "commits/" + s[child]["commit"])
        yield child + " parents", [p["sha"] for p in obj["parents"]], [s[parent]["commit"]]
        yield child + " paths", sorted(f["filename"] for f in obj["files"]), sorted(paths)


def main():
    index = json.loads(Path(__file__).with_name("snapshot.json").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", action="append", choices=sorted(index["sources"]))
    parser.add_argument("--refresh", action="store_true", help="also compare live GitHub metadata")
    parser.add_argument("--metadata-only", action="store_true", help="only compare live GitHub metadata")
    parser.add_argument("--lineage", action="store_true", help="also check historical parent and file lists")
    args = parser.parse_args()
    errors = 0
    if not args.metadata_only:
        count = 0
        for key in args.group or index["sources"]:
            src = index["sources"][key]
            print(f'Checking {key} at {src["commit"]}', flush=True)
            for file in src["files"]:
                try:
                    check_source(src, file, index)
                    count += 1
                except (OSError, URLError, ValueError, KeyError) as exc:
                    print(f'FAIL {file["path"]} {exc}', file=sys.stderr)
                    errors += 1
        print(f"{count} verified blobs, {errors} errors")
    checks = []
    if args.refresh or args.metadata_only:
        checks.append(refresh)
    if args.lineage:
        checks.append(lineage)
    for check in checks:
        try:
            for key, actual, expected in check(index):
                if actual == expected:
                    print(f"UNCHANGED {key} {actual}")
                else:
                    print(f"CHANGED {key} {expected} -> {actual}")
                    errors += 1
        except (OSError, URLError, ValueError, KeyError) as exc:
            print(f"Metadata check failed, {exc}", file=sys.stderr)
            errors += 1
    return int(errors > 0)


if __name__ == "__main__":
    sys.exit(main())
