#!/usr/bin/env bash
# Optional network step. Use an empty, private scratch directory.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
cd "${1:?give a scratch directory}"
get() {
  if [[ ! -e "$1" ]]; then
    curl -fLsS --retry 2 "$2" -o "$1"
  fi
}
stable=6be762c4573d467cf3159beda61a8e74cc269a36
night=06736177e9d43ae9f1e5669e3cafe737ab182569
master=59ff962f3afae4d1db1993e2fab02d43a2f5c349
get stable.tar.zst https://github.com/leanprover/lean4/releases/download/v4.37.1/lean-4.37.1-linux.tar.zst
get night.tar.zst https://github.com/leanprover/lean4-nightly/releases/download/nightly-2026-12-28/lean-4.39.0-nightly-2026-12-28-linux.tar.zst
get 6be.tar.gz "https://codeload.github.com/leanprover/lean4/tar.gz/$stable"
get 067.tar.gz "https://codeload.github.com/leanprover/lean4/tar.gz/$night"
get "$master.cpp" "https://raw.githubusercontent.com/leanprover/lean4/$master/src/kernel/type_checker.cpp"
get headers.deb 'https://apt.llvm.org/jammy/pool/main/l/llvm-toolchain-23/libc++-23-dev_23.1.9~++20261228023724+f0b172f3201d-1~exp1~20261228023736.114_amd64.deb'
get uv.tar.gz https://codeload.github.com/libuv/libuv/tar.gz/refs/tags/v1.53.0
sha256sum -c "$here/downloads.sha256"
python3 -B "$here/upstream_input.py" "$PWD/reporter"
