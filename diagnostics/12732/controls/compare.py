#!/usr/bin/env python3
"""Verify both integrated toolchains and identify exactly which editor results changed."""
import argparse
import json
from pathlib import Path

import check
import check_key
from check import expect


EXPECTED = {
    "": {"Mixed", "Hidden", "Guard", "Collision", "Reverse"},
    "-key": {"PrivateFirst", "VisibleFirst"},
    "-cross": {"PrivateFirst", "VisibleFirst"},
}
EVAL = {"Eval", "EvalMeta", "Late", "LateMeta"}


def validate(file, suite, native, fixed):
    if suite:
        check_key.check(file, native, "fixed" if fixed else "stock", suite == "-cross")
    else:
        check.check(file, native, fixed=fixed, runtime_view=fixed)
    doc = json.loads(file.read_text())
    expect(not doc.get("worker_override_sha256"), f"worker override in {file}")
    return doc


def compare(root, base, patched):
    versions = set()
    for mode in ("ir", "native"):
        native = mode == "native"
        total, changed, evals = 0, [], 0
        for suite, names in EXPECTED.items():
            def read(prefix, fixed):
                return validate(root / f"{prefix}{suite}-{mode}.json", suite, native, fixed)
            left = read(base, False)
            right = read(patched, True)
            for doc in (left, right):
                versions.add((doc["lean"]["stdout"], doc["lake"]["stdout"]))
            expect(left["config"] == right["config"] and left["providers"] == right["providers"],
                   "package configuration or imports changed")
            seen = set()
            for name, first in left["cases"].items():
                second = right["cases"][name]
                if name in EVAL:
                    evals += 1
                total += 1
                expect(first["source"] == second["source"], f"source changed in {name}")
                expect(check.batch_rows(name, first["build"]) == check.batch_rows(name, second["build"])
                       and first["build"]["exit"] == second["build"]["exit"], f"Lake changed in {name}")
                if first["lsp"]["diagnostics"] != second["lsp"]["diagnostics"]:
                    seen.add(name)
                    changed.append(f"{suite[1:] or 'controls'}/{name}")
            expect(seen == (set() if native else names), f"unexpected editor changes {suite} {seen}")
        print(f"{mode} compared {total} cases including {evals} evaluation controls")
        print(f"{mode} editor changes ({len(changed)})", ", ".join(changed) or "none")
    expect(len(versions) == 1, f"toolchain versions differ {versions}")
    print("All Lake results preserved. All expected editor changes verified.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--directory", type=Path, default=Path(__file__).resolve().parent)
    p.add_argument("--base", default="base")
    p.add_argument("--patched", default="patched")
    args = p.parse_args()
    compare(args.directory, args.base, args.patched)
