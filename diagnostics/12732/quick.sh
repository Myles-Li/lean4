#!/usr/bin/env bash
# Run the six IR controls with one matched Lean / Lake installation.
set -euo pipefail
if [[ $# -ne 3 || ! $1 =~ ^(stock|patched)$ ]]; then
  echo "Usage: bash quick.sh {stock|patched} /path/to/bin new-output-directory" >&2
  exit 2
fi
bin=$(realpath "$2")
mkdir "$3"
out=$(realpath "$3")
cd "$(dirname "$0")"
args=(--bin "$bin" --modes ir --modules Baz Meta Direct PrivateCheck MetaCheck Builtin)
python3 -B lake/build.py "${args[@]}" --out "$out/lake.json"
python3 -B server/replay.py "${args[@]}" --lake-serve --no-edits --out "$out/server.json"
python3 -B server/verify.py --profile "quick-$1" --server "$out/server.json" --lake "$out/lake.json" --self-test
