#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Use one isolated checkout for each cell. No elan or shared package cache.
set -euo pipefail
if [ $# != 5 ]; then
  echo 'Usage: bash build/batteries.sh TOOLCHAIN FAMILY EDIT NEW_DIR LOG_DIR' >&2
  exit 2
fi
tool=$(realpath "$1")
test -x "$tool/bin/lean" && test -x "$tool/bin/lake" || exit 2
if [[ -n ${ARCHIVES:-} ]]; then ARCHIVES=$(realpath "$ARCHIVES"); fi
family=$2
edit=$3
dir=$(realpath -m "$4")
log=$(realpath -m "$5")
mkdir -p "$log"
test ! -e "$log/status.txt" && test ! -e "$log/hash.txt" || exit 2
mkdir "$dir"
cd "$dir"
unset LEAN_PATH LEAN_SYSROOT LEAN_WORKER_PATH
export LEAN_NUM_THREADS=2 PATH="$tool/bin:$PATH" LAKE_HOME="$dir/home" XDG_CACHE_HOME="$dir/cache"
extract() {
  local rev=$1 digest=$2 file=$dir/$1.tar.gz
  if [[ -f "${ARCHIVES:-/nonexistent}/$rev.tar.gz" ]]; then
    file="$ARCHIVES/$rev.tar.gz"
  else
    curl -fsSL --retry 3 "https://codeload.github.com/leanprover-community/batteries/tar.gz/$rev" -o "$file"
  fi
  echo "$digest  $file" | sha256sum --check --status -
  echo "$digest  $rev.tar.gz" >> "$log/hash.txt"
  mkdir "$3"
  tar xzf "$file" -C "$3" --strip-components=1
}
case "$family" in
  historic)
    extract 62d8b462f0a9e25728779c692286e4e2ff287f21 c68f0005171fff30b77339187ca1f11b0f0811dd657aed32a0437017e595c7e1 work
    if [ "$edit" != original ]; then
      extract f5a814eb5689959d7cab58b7bf8f51955bd401aa ce199f87839da588d4c8922f1ef83851f6ebebd9995790c9dbe9a5e0d2fbb2a5 after
      case "$edit" in
        name) cp after/Batteries/Data/Array/Lemmas.lean work/Batteries/Data/Array/ ;;
        scan) cp after/Batteries/Data/Array/Scan.lean work/Batteries/Data/Array/ ;;
        migrated) cp after/Batteries/Data/Array/{Lemmas,Scan}.lean work/Batteries/Data/Array/
          cp after/lean-toolchain work/
          diff -qr work after ;;
        *) exit 2 ;;
      esac
    fi
    ;;
  current)
    test "$edit" = original
    extract 3424b3f227fd2cd7257cfb26a7f5ad44a6c0a470 c6e5eebb766f261921ee5ab6b70869d38d40306309c12953ba9eb89ba5381dc6 work ;;
  bump)
    test "$edit" = original
    extract eeea0b81360cb5a05ee32301845ca71d0144fe0b 82f4797898f9b54d65560b8733c5eb56e15fd1330d872cf21dc354d4c97c5f8d work ;;
  *) exit 2 ;;
esac
cd work
test "$(command -v lake)" = "$tool/bin/lake"
test "$(command -v lean)" = "$tool/bin/lean"
{
  lean --version
  lake --version
  cat lean-toolchain
  sha256sum Batteries/Data/Array/{Lemmas,Scan}.lean
} > "$log/version.txt"
run() {
  local name="$1" rc=0
  shift
  nice -n 10 lake build "$@" > "$dir/$name.raw" 2>&1 || rc=$?
  sed -e "s|$dir|WORK|g;s|$tool|TOOL|g" "$dir/$name.raw" > "$log/$name.log"
  echo "$name $rc" | tee -a "$log/status.txt"
}
run scan Batteries.Data.Array.Lemmas Batteries.Data.Array.Scan
if [ "$family" != historic ] || [ "${FULL_HISTORIC:-0}" = 1 ]; then run library Batteries; fi
if [ "$family" = bump ]; then run tests BatteriesTest; fi
