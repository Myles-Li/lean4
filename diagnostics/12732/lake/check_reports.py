"""Recheck saved Lake logs and plugin replays without running Lean."""
import argparse
from copy import deepcopy
from pathlib import Path
import json

from build import verify
from cases import CASES, MODES
from plugins import check as check_plugins


HISTORY = ("Baz", "Meta", "Direct", "PrivateCheck", "MetaCheck", "Builtin")
SMOKE = (*HISTORY, "PrivateBadValue", "MetaBadValue", "Repeat", "RepeatMeta",
         "PrivateMetaEdge", "Legacy")


def load(folder, name):
    return json.loads((folder / f"{name}.json").read_bytes())


def history(folder):
    for name, rev in (("rc", "83e54b65"), ("feb", "87ec768a")):
        report = load(folder, name)
        if rev not in report["lean"]:
            raise ValueError(("unexpected historical version", name))
        verify(report, ("ir",), HISTORY)
        print(name, "verified", len(report["results"]), "builds")


def full(folder, label, with_single):
    if label == "nightly":
        report = load(folder, "nightly-smoke")
        other = load(folder, "nightly-controls")
        if "7ce91483" not in report["lean"] or report["toolchain"] != other["toolchain"]:
            raise ValueError("Unexpected nightly toolchain")
        verify(report, MODES, SMOKE)
        verify(other, MODES, [m for m in CASES if m not in SMOKE])
        rows = report["results"] + other["results"]
    else:
        report = load(folder, label)
        verify(report, MODES, list(CASES))
        if with_single:
            from hybrid import verify as verify_hybrid
            from single_root import verify as verify_single

            for prefix, check in (("single-", verify_single), ("hybrid-", verify_hybrid)):
                sample = load(folder, prefix + label)
                check(sample, label)
                if report["toolchain"] != sample["toolchain"]:
                    raise ValueError(("Different toolchain", prefix, label))
        rows = report["results"]
    replay = load(folder, "plugins-" + label)
    check_plugins(replay)
    pre = load(folder, "preflight-" + label)
    if pre["build"]["exit"] != 0 or pre["setup"] != replay["results"][0]["setup"]:
        raise ValueError("Native configuration differs from preflight")
    for key, value in report["toolchain"].items():
        if not value == replay["toolchain"][key] == pre["toolchain"][key]:
            raise ValueError(("Mismatching binaries", key))
    counts = {mode: sum(not r["exit"] for r in rows if r["mode"] == mode) for mode in MODES}
    print(label, "verified", len(rows), "builds,", len(replay["interventions"]),
          "plugin replays. Accepted builds by mode", counts)
    return {(r["mode"], r["module"]): r for r in rows}, report, replay


def mutations(report, replay):
    modules = [r["module"] for r in report["results"] if r["mode"] == "ir"]
    trials = []
    for label in ("unexpected diagnostic", "wrong exit", "missing Bool", "lost plugin",
                  "false rejection", "stale receipt", "wrong case order"):
        data = deepcopy(report)
        rows = {(r["mode"], r["module"]): r for r in data["results"]}
        baz = rows["native", "Baz"]
        if label == "unexpected diagnostic":
            rows["ir", "Baz"]["output"] += "error: Bar.lean:2:0: unexpected failure\n"
        elif label == "wrong exit":
            baz["exit"] = 1
        elif label == "missing Bool":
            r = rows["ir", "MetaBadValue"]
            r["output"] = r["output"].replace("  Bool", "")
        elif label == "lost plugin":
            baz["setup"]["plugins"] = []
        elif label == "false rejection":
            for key in ("exit", "errors", "output"):
                baz[key] = rows["ir", "Baz"][key]
        elif label == "stale receipt":
            baz["output"] = baz["output"].replace("Built Baz", "Replayed Baz")
        else:
            data["results"].reverse()
        try:
            verify(data, MODES, modules)
        except ValueError:
            trials.append(label)
        else:
            raise ValueError(("Failed to reject mutation", label))
    for key, replacement in (("fixed_setup_sha256", "changed"), ("plugins", [])):
        data = deepcopy(replay)
        data["interventions"][0][key] = replacement
        try:
            check_plugins(data)
        except ValueError:
            trials.append(key)
        else:
            raise ValueError(("Failed to reject mutation", key))
    print("Rejected", len(trials), "in-memory mutations", ", ".join(trials))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--suite", nargs="+", choices=("history", "nightly", "base", "patched"),
                        default=["history", "nightly", "base", "patched"])
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--single", action="store_true", help="also check single-root experiments")
    args = parser.parse_args()
    results = {}
    for label in args.suite:
        if label == "history":
            history(args.dir)
            continue
        results[label], report, replay = full(args.dir, label, args.single)
        if args.self_test:
            mutations(report, replay)
    if "base" in results and "patched" in results:
        a, b = [load(args.dir, "preflight-" + tag) for tag in ("base", "patched")]
        runtime = "lib/lean/libleanshared.so"
        if a["toolchain"][runtime] == b["toolchain"][runtime]:
            raise ValueError("Both stages report the same Lean shared runtime")
        if a["external"] != b["external"] or a["compiler"] != b["compiler"]:
            raise ValueError("Different native build dependencies")
        if args.single:
            libraries = {load(args.dir, "single-" + tag)["profiles"]["plugin"]["sha256"]
                         for tag in ("base", "patched")}
            if len(libraries) != 1:
                raise ValueError("Provider binary digest changed between stages")
        for key in results["base"]:
            for field in ("sha256", "errors", "exit", "setup"):
                if results["base"][key][field] != results["patched"][key][field]:
                    raise ValueError(("Changed Lake observation", key, field))
        print("All selected source hashes, target diagnostics, exits and setup summaries agree.")
