#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 2 ] && [ "$#" -ne 4 ]; then
    echo "usage: bash mathlib/run.sh LEAN_4_38_RC1_ROOT NEW_OUTPUT [SOURCE_DIR CACHE_DIR]" >&2
    exit 2
fi
here=$(cd "$(dirname "$0")/.." && pwd)
root=$(cd "$1" && pwd)
mkdir "$2"
out=$(cd "$2" && pwd)
export LEAN_NUM_THREADS=1 LEAN_PATH='' TMPDIR="$out"
if [ "$("$root/bin/lean" --githash)" != 4b0b4e960f459d46bcc702df65fcda065cba602f ]; then
    echo "Expected the v4.38.0-rc1 distribution" >&2
    exit 2
fi
pin=59eeb892afd065d2c2235b764388c2ea2f47e00b
if [ "$#" -eq 4 ]; then
    downloads=$(cd "$3" && pwd)
    cache=$(cd "$4" && pwd)
else
    downloads="$out/downloads"
    cache="$out/cache"
    mkdir "$downloads" "$cache"
    cd "$downloads"
    curl -fsSL --retry 3 "https://codeload.github.com/leanprover-community/mathlib4/tar.gz/$pin" -o mathlib.tar.gz
    grep '  mathlib.tar.gz$' "$here/mathlib/sources.sha256" | sha256sum -c -
    tar -xOzf mathlib.tar.gz "mathlib4-$pin/lake-manifest.json" > manifest.json
    python3 -B - <<'PY'
import json, subprocess
for p in json.load(open("manifest.json", encoding="utf-8"))["packages"]:
    repo = p["url"].removeprefix("https://github.com/").removesuffix(".git")
    url = f"https://codeload.github.com/{repo}/tar.gz/{p['rev']}"
    subprocess.run(["curl", "-fsSL", "--retry", "3", url, "-o", p["name"]+".tar.gz"], check=True)
PY
fi
cd "$downloads"
sha256sum -c "$here/mathlib/sources.sha256"
tree="$out/mathlib"
mkdir -p "$tree/.lake/packages"
while read -r hash file; do
    dest="$tree/.lake/packages/${file%.tar.gz}"
    if [ "$file" = mathlib.tar.gz ]; then dest="$tree"; fi
    mkdir -p "$dest"
    tar --no-same-owner -xzf "$file" -C "$dest" --strip-components=1
done < "$here/mathlib/sources.sha256"
cd "$tree"
if [ "$#" -eq 2 ]; then
    bash "$here/mathlib/cache.sh" "$root" "$cache"
fi
(cd "$cache" && sha256sum --quiet -c "$here/mathlib/cache.sha256")
mapfile -t files < <(awk '{print $2}' "$here/mathlib/cache.sha256")
echo "Validated ${#files[@]} Lean archives"
"$root/bin/leantar" --jobs 1 -x "${files[@]/#/$cache/}"
cd "$here"
python3 -B build.py "$root" "$out/build" | tee "$out/build-rc.log"
python3 -B rc.py "$root" "$out/build" "$tree" "$out/rc.jsonl"
