#!/usr/bin/env bash
# Run once per tag in a disposable workspace. Leave the system toolchain alone.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
cd "${1:?give the scratch directory containing the pinned downloads}"
tag=${2:?stable or night}
cpu=${3:?an allowed logical CPU}
case "$tag" in
 stable) src=6be ;;
 night) src=067 ;;
 *) exit 2 ;;
esac
sha256sum -c "$here/downloads.sha256"
root="$PWD/rebuild-$tag"
mkdir "$root"
mkdir "$root"/{sdk,tree,build,results}
tar --zstd -xf "$tag.tar.zst" --strip-components=1 -C "$root/sdk"
tar -xzf "$src.tar.gz" --strip-components=1 -C "$root/tree"
dpkg-deb -x headers.deb "$root/headers"
if [[ "$tag" == night ]]; then
  tar -xzf uv.tar.gz --strip-components=2 -C "$root/build" libuv-1.53.0/include
fi
export REPORT_DIFF="$PWD/reporter/report.diff" REPORT_LEAN="$PWD/reporter/Report.lean"
export TMPDIR="$root" LEAN_NUM_THREADS=1 LEAN_PATH=""
unset LEAN_SYSROOT
cd "$here"
extra=(asym early eager trace-base trace-retry trace-select)
count=(count-base count-retry count-focus)
all=(base report retry select focus "${extra[@]}" "${count[@]}")
log="$root/results"
bin="$root/sdk/bin"
nice -n 7 python3 -B build.py "$tag" "$root/sdk" "$root/tree/src" \
  "$root/headers/usr/lib/llvm-23/include/c++/v1" "$root/build" "${all[@]}" > "$log/build-$tag.log" 2>&1
for exe in "${all[@]}"; do
  test ! -e "$bin/$exe"
  ln "$root/build/$exe" "$bin/$exe"
done
run_group() {
  local mode=$1
  shift
  nice -n 3 python3 -B run.py "$mode" "$tag" "$bin" "$root/tree" "$cpu" "$@" > "$log/$mode-$tag.jsonl"
}
main=(lean base report retry select focus)
run_group probe "${main[@]}" "${extra[@]}"
for mode in controls budget extra; do run_group "$mode" "${main[@]}"; done
run_group count "${count[@]}"
run_group bench base retry focus
python3 -B formal/check.py "$bin/lean" > "$log/selection-$tag.txt"
python3 -B defaults.py "$bin/lean" > "$log/defaults-$tag.txt"
echo "Saved $log"
