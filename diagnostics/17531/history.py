"""Stock-only reproduction of the historical comparison (Python 3.10+)."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
VERSIONS = {
    "6caaee842e9495688c1567e78c0e68dbb96942aa": "4.19.0",
    "8185b79b75343c6e496ef82fa3f878818ce9ef34": "4.20.0-rc1",
    "97c12b4b3a30da846df0acb6ea9bedffa21428ea": "4.37.0-rc2",
    "4b0b4e960f459d46bcc702df65fcda065cba602f": "4.38.0-rc1",
    "7ce91483473c10498e939add51e96b26f0008bbb": "nightly-2026-12-26",
    "c2d55cda014646dd97e790743207ee6cdfb0f106": "nightly-2026-12-27",
    "10a199ed5bdc1a997d2c8f9775cda8db49d1159e": "master-10a199e",
}
ENV = dict(os.environ, LEAN_PATH="", LEAN_NUM_THREADS="1")
CASES = ["Flip", "Reported", "Matrix", "Without"]
FAIL = "found an applicable rewrite lemma, but the corresponding tactic failed:"
OK = "Try this:"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def invoke(cmd, data, env=ENV):
    start = time.monotonic()
    p = subprocess.run(cmd, input=data, env=env, capture_output=True, timeout=240)
    return dict(sha256=sha(data), status=p.returncode, seconds=round(time.monotonic()-start, 5),
                stdout=p.stdout.decode(), stderr=p.stderr.decode())


def messages(row):
    return [json.loads(line) for line in row["stdout"].splitlines()]


def check_history(index):
    version = VERSIONS[index["commit"]]
    assert version in index["version"] or version.startswith("master-")
    for case in CASES:
        row = index["cases"][case]
        assert sha((HERE / "cases" / (case + ".lean")).read_bytes()) == row["sha256"]
        assert row["status"] == int(case == "Without") and not row["stderr"]
        events = messages(row)
        info = [m["data"] for m in events if m["severity"] == "information"]
        if case == "Without":
            errors = [m for m in events if m["severity"] == "error"]
            assert len(errors) == 1 and errors[0]["pos"]["line"] == 3
            error = errors[0]["data"]
            assert "h.right" in error and "0 + a = b" in error
            assert "but is expected to have type\n  a = b" in error
            continue
        if case == "Matrix":
            info = [t for t in info if "rw [Nat.zero_add] at h" in t]
        if case == "Reported":
            assert "rw [Nat.add_zero] at h" in info[0]
        if case == "Flip":
            assert all("rw [e] at h" in t for t in info)
        selected = {"Flip": [0, 1], "Reported": [0]*20, "Matrix": [0, 1, 0, 0]}[case]
        assert len(info) == len(selected), (case, info)
        assert all(t.startswith(OK if (version == "4.19.0" or good) else FAIL)
                   for t, good in zip(info, selected)), (version, case, info)
    return version


def collect(root):
    lean = root.resolve() / "bin/lean"
    def read(flag):
        return subprocess.check_output([lean, flag], env=ENV, text=True).strip()
    index = dict(commit=read("--githash"), version=read("--version"), cases={})
    for case in CASES:
        data = (HERE / "cases" / (case + ".lean")).read_bytes()
        index["cases"][case] = invoke([lean, "-j1", "--json", "--stdin"], data)
    return index


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable Python assertions")
    for arg in sys.argv[1:]:
        path = Path(arg)
        if path.is_file():
            print("PASS", check_history(json.loads(path.read_bytes())))
        else:
            result = collect(path)
            print(json.dumps(result, ensure_ascii=False))
            print("PASS", check_history(result), file=sys.stderr)
