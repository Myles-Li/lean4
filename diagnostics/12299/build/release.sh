#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Reproduce the three historical toolchain choices without changing elan.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=lean4-nightly
case "$1" in
  report)
    tag=nightly-2026-02-03; asset=lean-4.29.0-$tag-linux.tar.zst
    digest=6a0de69748f899ab8a694c6f7391e0a58d0c229dce249dc60d3af39a043cbb0b
    commit=e02a140080b8d7d4b598bffa23fb8bdf6e95e8eb ;;
  prbase)
    tag=nightly-2026-03-05; asset=lean-4.30.0-$tag-linux.tar.zst
    digest=1a0942f5943b31d6567cbdd393bb4bb051492614f1aa0ccf482bc2feee18340e
    commit=333ab1c6f0ce11f33551d6a736054cb72812cad9 ;;
  pr)
    repo=lean4-pr-releases; tag=pr-release-12703-035baff; asset=lean-4.30.0-pre-linux.tar.zst
    digest=1d07d10f0fc76e5d8c65eaa855e012178b6f524fd1c1033286f7e8b8eba19935
    commit=035baff73b4071e9dfd7c70810fe85a274ab3080 ;;
  *) echo 'Usage: bash build/release.sh report|prbase|pr NEW_DIRECTORY' >&2; exit 2 ;;
esac
mkdir "$2"
dst=$(realpath "$2")
file=$dst/$asset
if [[ -n ${ARCHIVES:-} && -f "$ARCHIVES/$1.tar.zst" ]]; then
  file="$ARCHIVES/$1.tar.zst"
else
  curl -fsSL --retry 3 "https://github.com/leanprover/$repo/releases/download/$tag/$asset" -o "$file"
fi
echo "$digest  $file" | sha256sum -c -
python3 -B "$here/unzstd.py" < "$file" | tar xf - --strip-components=1 -C "$dst"
"$dst/bin/lean" --version
test "$("$dst/bin/lean" --githash)" = "$commit"
