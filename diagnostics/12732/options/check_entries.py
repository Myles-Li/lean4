"""Validate the built-in entrypoint report against one of three explicit expectations.

SPDX-License-Identifier: MIT
"""
import argparse
import json
from pathlib import Path

from entrypoints import IMPORTS, KEY


def require(value, message):
    if not value:
        raise ValueError(message)


def verify(report, expect):
    require([c["module"] for c in report["cases"]] == list(IMPORTS), "Wrong case list")
    for case in report["cases"]:
        mod = case["module"]
        known = mod in {"CDirect", "CMeta"}
        require(case["import"] == IMPORTS[mod], mod)
        require(case["verified_files"] == ["bin/lean", "lib/lean/libleanshared.so"], "Worker mismatch")
        require(case["watchdog_exit"] == 0, "Watchdog error")
        for k in ("lake_exit", "cli_weak_exit", "cli_strict_exit"):
            require(case[k] == int(not known), f"{mod} {k}")
        require(case["cli_weak"] == f"Weak present = {str(known).lower()}", case["cli_weak"])
        expected = "Weak present = true" if known else f"unknown configuration option '{KEY}'"
        require(case["cli_strict"].endswith(expected), case["cli_strict"])
        for side in ("lake", "lsp"):
            indirect = mod == "CIndirect" and side == "lsp"
            visible = known or (indirect and expect == "baseline")
            raw = known or (indirect and expect in {"baseline", "split"})
            messages = case[side]
            info = {m["line"]: m["message"] for m in messages if m["severity"] == 3}
            errors = {m["line"]: m["message"] for m in messages if m["severity"] == 1}
            require(len(messages) == len(info) + len(errors), f"{mod} unexpected diagnostic")
            require(set(info) == {5, 8, 11, 14, 31}, f"{mod} {side} missing marker")
            require(info[5] == f"Weak present = {str(visible).lower()}", info[5])
            require(info[8] == f"Raw registration = {str(raw).lower()}", info[8])
            require(info[11] == ('"eval-present"' if raw else '"eval-absent"'), info[11])
            setting = f"set_option {KEY} true"
            header = setting if visible else f"-- {setting} -- unknown option"
            require([s for s in info[14].splitlines() if KEY in s] == [header], info[14])
            require(info[31] == "Nat : Type", info[31])
            expected_errors = {} if visible else {
                i: f"Unknown option `{KEY}`" for i in (16, 18, 21, 23, 26)}
            require(errors == expected_errors, f"{mod} {side} unexpected errors {errors}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("report", type=Path)
    p.add_argument("--expect", choices=("baseline", "parity", "split"), required=True)
    args = p.parse_args()
    verify(json.loads(args.report.read_text()), args.expect)
    print(f"All four import cases match the {args.expect} expectation.")
