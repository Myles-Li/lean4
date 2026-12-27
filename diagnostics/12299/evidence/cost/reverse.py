#!/usr/bin/env python3
"""Replay a user rule that competes with the default simp direction."""
# SPDX-License-Identifier: MIT
import argparse
import os
import re
import subprocess

from measure import HERE, sha


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("variant", choices=("stock", "post", "patched"))
    p.add_argument("--lean", default="lean")
    p.add_argument("--path", default="")
    args = p.parse_args()
    env = dict(os.environ)
    env.pop("LEAN_PATH", None)
    if args.path:
        env["LEAN_PATH"] = args.path
    text = (HERE / "Reverse.lean").read_text(encoding="utf8")
    print(subprocess.check_output([args.lean, "--version"], text=True).strip())
    print(f"Expected behavior for {args.variant}")
    marker = "  simp [window]"
    if text.count(marker) != 1:
        raise ValueError("unknown fixture")
    plain = text.replace(marker, "  simp")
    local = plain.replace("example (xs", "attribute [local simp] window\n\nexample (xs")
    patched = args.variant == "patched"
    for tag, src, expected in [
            ("plain", plain, "" if patched else "unsolved goals"),
            ("explicit", text, "maximum recursion depth" if patched else ""),
            ("local", local, "maximum recursion depth" if patched else ""),
            ("only", text.replace(marker, "  simp only [window]"), "")]:
        cp = subprocess.run([args.lean, "-j1", "--stdin"], env=env, input=src.encode("utf8"),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
        output = cp.stdout.decode("utf8")
        print(f"{tag} {sha(src)} exit {cp.returncode}")
        if output:
            print(output.rstrip())
        if cp.returncode != int(bool(expected)) or expected not in output:
            raise ValueError(f"unexpected status for {tag}")
        if expected and len(re.findall(r"(?m)^<stdin>:\d+:\d+: error:", output)) != 1:
            raise ValueError(f"unexpected Lean error count for {tag}")
        if not expected and output.strip():
            raise ValueError(f"spurious diagnostic for {tag}")
        if patched and tag == "explicit" and "Possibly looping simp theorem" not in output:
            raise ValueError(f"missing loop warning for {tag}")


if __name__ == "__main__":
    main()
