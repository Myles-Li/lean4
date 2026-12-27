"""Check raw diagnostics and sources. No compiler or network needed."""
import json
from pathlib import Path
import sys

from build import HERE, ORIGINAL, digest
from history import check_history, messages, VERSIONS, FAIL, OK, sha
from collect import UPSTREAM, ROLES, paste

FIXED = "a6afdba4ef6b864281a0d3d5abe6f8c24d5ac7ab6240690821e57117dd11f8ed"
REGRESSIONS = {"Regression": 1, "Expected": 3, "ApiExpected": 2}
ERRORS = {"Missing": "Could not find any lemmas which can rewrite the hypothesis h",
          "Without": "0 + a = b", "Pasted": "P a\nbut is expected to have type\n  P b",
          "PendingPasted": "⊢ False"}
SAME = set(ERRORS) | {"Target", "Macro", "MultiRuleClose", "Paste20", "Exposed", "PendingExposed"}


def audit(log, build, day=None):
    patch = (HERE / "Regression.patch").read_text(encoding="utf-8").splitlines()
    assert patch[3] == "+++ b/tests/elab/rwAtHyp.lean"
    assert all(line.startswith("+") for line in patch[5:])
    assert [line[1:] for line in patch[5:]] == (HERE / "cases/Regression.lean").read_text(
        encoding="utf-8").splitlines()
    meta, *entries = map(json.loads, log.read_text(encoding="utf-8").splitlines())
    trace = build.read_text(encoding="utf-8")
    if day:
        assert VERSIONS[meta["commit"]] == "nightly-2026-12-" + day
    assert meta["modules"] == {"stock": ORIGINAL, "fixed": FIXED}
    assert meta["patch"] == digest(HERE / "TryThis.patch")
    assert meta["frontend"] == digest(HERE / "Frontend.lean")
    assert meta["commit"] in meta["version"] and meta["version"] in trace
    assert "patch " + meta["patch"] in trace
    for role in ("stock", "fixed"):
        assert f"{role} driver {meta['bins'][role]}" in trace
        assert f"{role} Lean/Meta/Tactic/TryThis.lean {meta['modules'][role]}" in trace
    assert meta["bins"]["stock"] != meta["bins"]["fixed"]
    data = {(r["case"], r["role"]): r for r in entries}
    hashes = {p.stem: digest(p) for p in (HERE / "cases").glob("*.lean")}
    hashes.update({"upstream/" + n: h for n, h in UPSTREAM.items()})
    hashes["Paste20"] = sha(paste(data["Reported", "fixed"]))
    assert set(data) == {(n, v) for n in hashes for v in ROLES}
    assert len(entries) == len(data)
    for (name, role), row in data.items():
        assert row["sha256"] == hashes[name] and not row["stderr"], (name, role)
        assert row["seconds"] > 0
        fixed = role == "fixed"
        errors = [m for m in messages(row) if m["severity"] == "error"]
        count = int(name in ERRORS)
        if name == "Paste20":
            count = 5
        if not fixed:
            count = REGRESSIONS.get(name, count) + int(name == "EditProbe")
        assert row["status"] == int(count > 0) and len(errors) == count, (name, role, errors)
        if not fixed or name in SAME or name.startswith("upstream/"):
            assert row["stdout"] == data[name, "official"]["stdout"], (name, role)
        if name in ERRORS:
            assert ERRORS[name] in errors[0]["data"]
            assert errors[0]["pos"]["line"] == {
                "Missing": 2, "Pasted": 8, "Without": 3, "PendingPasted": 6}[name]
            if name == "Without":
                assert "h.right" in errors[0]["data"] and errors[0]["data"].endswith("  a = b")
            if name == "PendingPasted":
                assert errors[0]["kind"] == "Tactic.unsolvedGoals"
            if name == "Pasted":
                assert errors[0]["data"].endswith("  rule h")
        if name in REGRESSIONS:
            if not fixed:
                assert [m["pos"]["line"] for m in errors] == {
                    "Regression": [6], "Expected": [6, 25, 36], "ApiExpected": [15, 35]}[name]
            assert all("Docstring on `#guard_msgs`" in m["data"] for m in errors)
            if fixed:
                assert not row["stdout"]
        if name == "EditProbe" and not fixed:
            assert "expected one code action, got 0" in errors[0]["data"]

    for role in ("stock", "fixed"):
        fixed = role == "fixed"

        def info(name):
            return [m["data"] for m in messages(data[name, role]) if m["severity"] == "information"]

        def flags(name, where=""):
            return "".join("+" if t.startswith(OK) else "-" for t in info(name)
                           if t.startswith((OK, FAIL)) and where in t)

        assert flags("Flip") == ("++" if fixed else "-+")
        assert flags("Matrix", "rw [Nat.zero_add] at h") == ("++++" if fixed else "-+--")
        assert flags("Projection") == ("++" if fixed else "-+")
        assert flags("AutoClose") == ("++" if fixed else "--")
        assert flags("Macro") == "-"
        assert flags("Target") == "++"
        assert flags("HiddenLocation") == ("+" if fixed else "-")
        assert "(expose_names; rw [e] at h_1)" in info("HiddenLocation")[0]
        assert flags("MultiRule") == ("+-" if fixed else "-+")
        assert flags("MultiRuleClose") == "-"
        assert "(expose_names; rw [e, f] at h)\n  -- P b" in info("MultiRuleClose")[0]
        assert flags("Reintro") == ("--" if fixed else "-+")
        for name in ["MultiRule", "Reintro"]:
            assert len(info(name)) == 2
            for t, result in zip(info(name), ["P c", "P b"]):
                assert "rw [e, ← f] at h" in t and "-- " + result in t
        assert flags("HeadBeta") == ("++" if fixed else "--")
        assert all("rw [e] at h" in t for t in info("HeadBeta"))
        assert flags("Collision") == ("++" if fixed else "+-")
        assert flags("Pending") == ("++" if fixed else "--")
        head = "(expose_names; rw [rule_1] at h)" if fixed else "rw [rule_1] at h"
        assert info("Collision")[0] == f"Try this:\n  [apply] {head}\n  -- P b"
        if fixed:
            assert info("Pending")[0] == f"Try this:\n  [apply] {head}\n  -- P a"
        assert flags("Metadata") == ("++" if fixed else "+-")
        assert sum("noImplicitLambda" in t for t in info("Metadata")) == 2
        assert info("Metadata").count("goal == expected: false, hypothesis == expected: true") == 2
        edits = [json.loads(t.removeprefix("verified edit: "))["newText"]
                 for t in info("EditProbe") if t.startswith("verified edit: ")]
        assert edits == ["rw [e] at h", "(expose_names; rw [_e_1] at h)"] + ["rw [e] at h"]*fixed
        assert flags("Reported") == ("++++++--+++++++-----" if fixed else "-"*20)
        shown = info("Reported")
        assert "rw [Nat.add_zero] at h" in shown[0]
        if fixed:
            states = info("Paste20")
            assert len(states) == 20
            for i, (msg, state) in enumerate(zip(shown, states), start=1):
                advertised = msg.splitlines()[2].strip().removeprefix("-- ")
                if msg.startswith(OK):
                    assert f"\nh : {advertised}\n⊢ True" in state, (i, state)
                elif i in (7, 8):
                    assert "Nat.zero" in advertised
                    assert f"\nh : {advertised.replace('Nat.zero', '0')}\n⊢ True" in state
            failures = [m for m in messages(data["Paste20", role]) if m["severity"] == "error"]
            assert [m["pos"]["line"] for m in failures] == [62, 66, 70, 74, 78]
            assert all(m["kind"] == "Tactic.unsolvedGoals" and m["data"].count("⊢ Nat") == 2
                       for m in failures)
    print("PASS", VERSIONS[meta["commit"]], len(hashes), "inputs,", len(entries), "runs")


def saved():
    base = HERE / "records"
    history = sorted((base / "history").glob("*.json"))
    assert len(history) == 4
    for path in history:
        assert path.stem == check_history(json.loads(path.read_bytes()))
        print("PASS", path.stem)
    for day in ("26", "27"):
        audit(base / f"run{day}.jsonl", base / f"build{day}.log", day)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable Python assertions")
    if len(sys.argv) == 1:
        saved()
    else:
        audit(*map(Path, sys.argv[1:]))
