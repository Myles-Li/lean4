#!/usr/bin/env bash
# Standard library only. This verifies recorded observations and runs no Lean processes.
set -euo pipefail
cd "$(dirname "$0")"
if [[ -f SHA256SUMS ]]; then sha256sum -c --quiet SHA256SUMS; fi
python3 -B review/check_archives.py --self-test
python3 -B history/verify_window.py
python3 -B review/check_historical.py
python3 -B lake/check_reports.py --single --self-test
python3 -B server/verify.py --self-test
python3 -B review/count_pairs.py --core base patched --order base patched
for profile in base patched; do
  python3 -B review/original.py --profile "$profile" --check "review/$profile-original.json" --self-test
done
python3 -B history/verify_lint.py history/lint-base.json history/lint-patched.json --patch fix/lean-12732.patch
python3 -B controls/compare.py
python3 -B options/compare.py --directory options
python3 -B imports/verify.py imports/base.json imports/patched.json --raw --failed-abi imports/abi-failure.json --negative-controls imports/base-order.json
for p in rc feb; do python3 -B imports/order.py "imports/$p-order.json" --legacy --verify-only; done
for p in nightly base patched; do python3 -B imports/order.py "imports/$p-order.json" --verify-only; done
python3 -B fix/snapshot_check.py
python3 -B fix/supplement_check.py
python3 -B audit/confirm.py audit/stage1/comparison.json
python3 -B audit/confirm_stress.py audit/stage1/stress-comparison.json
python3 -B build/cli_cost.py evidence/cli.json
python3 -B build/cli_cost.py evidence/cli-equal.json
python3 -B build/check_receipts.py
python3 -B build/tables.py
echo 'All offline checks passed.'
