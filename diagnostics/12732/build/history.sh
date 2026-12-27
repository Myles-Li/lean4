#!/usr/bin/env bash
# Download a historical toolchain to a new directory and verify the release asset before unpacking it.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
name=$1
case "$name" in
  rc) repo=lean4; tag=v4.29.0-rc2; version=4.29.0-rc2; hash=1e70d81243e36cd673b1ef42192f9b92ae28135c7b47fe846fd3a8555eac2cb2 ;;
  feb) repo=lean4-nightly; tag=nightly-2026-02-25; version=4.30.0-$tag; hash=d2b0a1ef992fbc4ed29b489bc290e66a2e2db91999365c2b4da3950838534d77 ;;
  oct15) repo=lean4-nightly; tag=nightly-2025-10-15; version=4.25.0-$tag; hash=c2c66eb252941c0b37e93316e0b747dc874e5fd47571d94ec254acfaeb32139f ;;
  oct16) repo=lean4-nightly; tag=nightly-2025-10-16; version=4.25.0-$tag; hash=0e2c5e24b77ecdb04335d041d1e9234866585f7d0fb5d29daa82e953d771a34f ;;
  *) echo "Expected rc, feb, oct15 or oct16" >&2; exit 2 ;;
esac
mkdir "$name"
mkdir -p archives
file="archives/$name.tar.zst"
test ! -e "$file"
curl -fsSL --retry 3 "https://github.com/leanprover/$repo/releases/download/$tag/lean-$version-linux.tar.zst" -o "$file"
echo "$hash  $file" | sha256sum -c -
python3 -B "$here/unzstd.py" < "$file" | tar -xf - --strip-components=1 -C "$name"
"$name/bin/lean" --version
