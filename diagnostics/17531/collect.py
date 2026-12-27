"""Replay the same bytes through the distribution, stock relink and candidate."""
import json
import os
from pathlib import Path
import subprocess
import sys

from build import digest, HERE, MODULE
from history import ENV, invoke, messages, sha, VERSIONS

PIN = "10a199ed5bdc1a997d2c8f9775cda8db49d1159e"
UPSTREAM = {
    '3922': '0a0fe08ada59048d17c1f26ce51cdc47a171efa5432a62014e2a1caf0f686b23',
    '5407': 'e143f0b276d5c22a5974203ba78bdd8df94de213a1db713a6595548a6dcc0887',
    '5634': '4ebd8c1831fd768263ce4e1cbe2d0993d0f16c3cf48640377d90aba6d4e77a88',
    '5993': 'e554bcb3f314b86ed20d8ff5f7da970e269ce989711ebd97d4446b9551fad256',
    'rewrites': 'face429d6a5d7242209cc1ae18d947f08bb0808b0d332efcfb65915ab95d1314',
    'rwa': '0295ba5ae06e5563354618bba6a1fecb601817319a164fe41010c5870c6803dc',
}
ROLES = ["official", "stock", "fixed"]


def download(folder):
    folder.mkdir(exist_ok=True)
    for name, expected in UPSTREAM.items():
        path = folder / (name + ".lean")
        if not path.exists():
            url = f"https://raw.githubusercontent.com/leanprover/lean4/{PIN}/tests/elab/{path.name}"
            subprocess.run(["curl", "-fsSL", "--retry", "3", url, "-o", path], check=True)
        if digest(path) != expected:
            raise ValueError(path.name)


def paste(row):
    """Insert every printed tactic into its own copy of the input and capture the state."""
    lines = (HERE / "cases/Reported.lean").read_text(encoding="utf-8").splitlines()
    assert lines[2].strip() == "rw? at h"
    out = ["set_option linter.unusedVariables false"]
    for m in messages(row):
        if m["severity"] != "information":
            continue
        text = m["data"].splitlines()[1].strip().removeprefix("[apply] ")
        out.extend([lines[1], "  " + text, "  trace_state", lines[3]])
    assert len(out) == 81
    return ("\n".join(out) + "\n").encode()


def run(root, work, upstream, output):
    download(upstream)
    lean = root / "bin/lean"
    commit = subprocess.check_output([lean, "--githash"], text=True, env=ENV).strip()
    assert commit in VERSIONS
    meta = dict(commit=commit, version=subprocess.check_output([lean, "--version"],
                text=True, env=ENV).strip(), patch=digest(HERE / "TryThis.patch"),
                frontend=digest(HERE / "Frontend.lean"), modules={}, bins={})
    assert digest(work / "TryThis.patch") == meta["patch"]
    assert digest(work / "Frontend.lean") == meta["frontend"]
    runners = {"official": ([lean, "-j1", "--json", "--stdin"], ENV)}
    for v in ("stock", "fixed"):
        f = work / v
        meta["modules"][v] = digest(f / MODULE)
        meta["bins"][v] = digest(f / "driver")
        runners[v] = ([f / "driver", root], dict(ENV, LEAN_PATH=str(f)))
    inputs = {p.stem: p.read_bytes() for p in sorted((HERE / "cases").glob("*.lean"))}
    inputs.update({"upstream/" + n: (upstream / (n + ".lean")).read_bytes() for n in UPSTREAM})
    with output.open("x", encoding="utf-8") as log:
        def write(data):
            print(json.dumps(data, ensure_ascii=False), file=log, flush=True)
        write(meta)
        bundle = None
        for i, name in enumerate([*inputs, "Paste20"]):
            data = bundle if name == "Paste20" else inputs[name]
            print(name, end=" ", flush=True)
            for role in (ROLES if i % 2 == 0 else ROLES[::-1]):
                cmd, env = runners[role]
                row = invoke(cmd, data, env)
                write(dict(case=name, role=role, **row))
                print(f"{role}={row['status']}", end=" ", flush=True)
                if name == "Reported" and role == "fixed":
                    bundle = paste(row)
            print(flush=True)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable Python assertions")
    run(*(Path(p).resolve() for p in sys.argv[1:]))
