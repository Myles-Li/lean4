#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Record actual source, imported library and launcher identities in a snapshot.
set -euo pipefail
unset LEAN_PATH LEAN_SYSROOT LEAN_WORKER_PATH
cd "$(realpath "$1")"
test "$(bin/lean --print-prefix)" = "$PWD"
bin/lean --version
bin/lake --version
sha256sum src/lean/Init/Data/Array/Lemmas.lean lib/lean/Init/Data/Array/Lemmas.olean \
  lib/lean/Init/Data/Array/Lemmas.olean.private bin/lean bin/lake
