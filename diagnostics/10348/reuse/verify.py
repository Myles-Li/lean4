#!/usr/bin/env python3
"""Check recorded documents, barriers, worker identities, probe events and timing inputs."""
import argparse
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import re
import statistics

import auxiliary
import probe


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def transcript(log, inputs):
    check(log["exit"] == 0, "nonzero exit")
    worker_ids = list(map(tuple, log["worker_pid_and_start_ticks"]))
    check(len(worker_ids) == len(inputs) and len(set(worker_ids)) == 1, "worker identity")
    check(len(log["elapsed_ns"]) == len(inputs) and min(log["elapsed_ns"]) > 0, "timings")
    uri = log["uri"]
    source, results = "", []
    pending = diagnostics = None

    def offset(p):
        # These Lean documents contain only BMP characters.
        return sum(map(len, source.splitlines(True)[:p["line"]])) + p["character"]

    for event in log["events"]:
        version = len(results) + 1
        sent, got = event.get("send", {}), event.get("recv", {})
        method, p = sent.get("method"), sent.get("params", {})
        if method in ("textDocument/didOpen", "textDocument/didChange"):
            doc = p["textDocument"]
            check(pending is None and doc["version"] == version and doc["uri"] == uri, doc)
            if version == 1:
                source = doc["text"]
            else:
                edit, = p["contentChanges"]
                a, b = (offset(edit["range"][key]) for key in ["start", "end"])
                source = source[:a] + edit["text"] + source[b:]
            check(source == inputs[version - 1], ("input mismatch", version))
            pending = "need barrier"
            diagnostics = None
        if method == "textDocument/waitForDiagnostics":
            check(pending == "need barrier" and p == {"uri": uri, "version": version}, p)
            pending = sent["id"]
        if got.get("method") == "textDocument/publishDiagnostics" and pending is not None:
            params = got["params"]
            if params.get("version") == version and params["uri"] == uri:
                check(not params.get("isIncremental"), "incremental publication")
                diagnostics = params["diagnostics"]
        if pending is not None and "method" not in got and got.get("id") == pending:
            check(got["result"] == {} and diagnostics is not None, ("barrier", version))
            results.append(diagnostics)
            pending = None
    check(pending is None and len(results) == len(inputs), "missing barrier")
    return results


def clean(diags):
    check([(d["severity"], d["message"].strip()) for d in diags] == [(3, "Nat : Type")], diags)


def probe_check(data, policy):
    plan = list(probe.plan())
    all_diags = transcript(data["lsp"], [source for _, source in plan])
    check(len(data["rows"]) == len(plan), "probe row count")
    names = ["ABC", "", "", "BC", "C", "T", "", "C", "C", "BC", "C", "BC",
             "ABC", "C", "ABC", "C", "ABC", "ABC", "C", "C", ""]
    for i, ((label, src), diags, row) in enumerate(zip(plan, all_diags, data["rows"]), 1):
        clean(diags)
        check((row["version"], row["edit"], row["diagnostics"]) == (i, label, diags), row)
        headers = names[i - 1]
        if ((policy == "all" and i not in (2, 3, 21)) or
                (policy in ("context", "shared") and i not in (2, 3, 4, 6, 21)) or
                (policy == "visibility" and i in (9, 12, 14, 16))):
            headers = "".join(re.findall(r'logged "H([A-Z])"', src))
        exporting = "public def" in src
        if policy == "stock":
            exporting = i in (15, 16, 18, 19, 20, 21)
        bodies = re.findall(r':= logged "([a-z]+)"', src)
        if i in (2, 21) or (i == 7 and policy in ("stock", "visibility")):
            bodies = bodies[-1:]
        expected = [f"H{h} {str(exporting).lower()}" for h in headers]
        expected += [f"{b} false" for b in bodies]
        check(sorted(expected) == sorted(row["events"]), (i, expected, row["events"]))


def aux_check(data, policy):
    all_diags = transcript(data["lsp"], auxiliary.plan())
    check(len(data["rows"]) == 3, "auxiliary row count")
    previous = None
    for i, (diags, row) in enumerate(zip(all_diags, data["rows"]), 1):
        check(row["version"] == i and row["diagnostics"] == diags, row)
        stale = i == 2 and policy in ("stock", "visibility")
        name, value = ("h", "2") if stale else ("g", "1")
        expected = [f"private def f : Nat :=\n{name}", value, "Nat : Type"]
        check([(d["severity"], d["message"].strip()) for d in diags] == [(3, m) for m in expected], diags)
        ev = row["events"]
        check(len(ev) == (1 if stale else 2), (i, ev))
        check(sum(s.startswith("no-fvar ") for s in ev) == 1, ev)
        ref = next((s.split()[0] for s in ev if not s.startswith("no-fvar ")), previous)
        for s in ev:
            mapping = dict(re.findall(r"(\w+)=(\S+?)(?=,|\])", s))
            check(set(mapping) == set("fghk" if i == 1 else "fgh"), s)
            check(ref == mapping[name], (s, ref, name))
        previous = ref


def timing_inputs(samples):
    """Specify the expected texts independently of the generator in bench.py."""
    def doc(lines):
        return "module\n" + "\n".join(lines) + "\n#check Nat\n"

    def recursive(a=2, b=4, public=""):
        return doc(["mutual", "  def f : Nat → Nat", f"    | 0 => {a}",
                    "    | n+1 => g n", f"  {public}def g : Nat → Nat",
                    f"    | 0 => {b}", "    | n+1 => f n", "end"])

    def block(n, first="f0", a=1, last="f", b=1, typ="Nat", public=""):
        return doc(["mutual", f"  def {first} : Nat := {a}"]
                   + [f"  def f{i} : Nat := 1" for i in range(1, n-1)]
                   + [f"  {public}def {last}{n-1} : {typ} := {b}", "end"])

    cases = [
        ("single", doc(["def f : Nat := 1"]), [("body", doc(["def f : Nat := 2"]))]),
        ("rec", recursive(), [("tail-body", recursive(b=5)), ("first-grow", recursive(a=20)),
                              ("tail-public", recursive(public="public "))]),
    ]
    for n in (3, 32):
        targets = [
            ("tail-body", block(n, b=2)), ("first-body", block(n, a=2)),
            ("first-grow", block(n, a=10)), ("tail-type", block(n, typ="Int")),
            ("tail-name", block(n, last="g")), ("tail-public", block(n, public="public ")),
            ("first-name", block(n, first="g0")),
        ]
        if n == 32:
            targets.append(("drop-tail", block(31)))
        cases.append((str(n), block(n), targets))

    for group, base, targets in cases:
        yield group + "/" + targets[0][0], "setup", base
        for label, edited in targets:
            case = group + "/" + label
            for i in range(samples // 2 + 1):
                yield case, ("edit" if i else "warmup"), edited
                yield case, ("undo" if i else "warmup"), base


def bench_check(data, by_direction=False):
    samples = data["samples"]
    check(samples >= 2 and samples % 2 == 0, "unbalanced sample count")
    check(data["LEAN_NUM_THREADS"] == 2, "unexpected thread setting")
    check(data["server_args"] in ([], ["-Dserver.reportDelayMs=0"]), "unexpected arguments")
    builds = list(data["lean"])
    check(1 <= len(builds) <= 3, "unexpected build count")
    orders = list(itertools.permutations(builds)) * (2 if len(builds) == 2 else 1)
    check(orders == list(map(tuple, data["order"])), "unexpected block order")
    expected = [(i, name) for i, order in enumerate(orders) for name in order]
    check(expected == [(r["block"], r["name"]) for r in data["runs"]], "missing timing blocks")
    seq = list(timing_inputs(samples))
    check(hashlib.sha256(json.dumps(seq).encode()).hexdigest() == data["inputs_sha256"],
          "wrong workload hash")
    check([(c, step) for c, step, _ in seq] == list(map(tuple, data["schedule"])), "schedule mismatch")
    inputs = [src for _, _, src in seq]
    binaries, groups = {}, {}
    for run in data["runs"]:
        name, log = run["name"], run["log"]
        key = tuple(sorted(log["worker_sha256"].items()))
        check(key and binaries.setdefault(name, key) == key, "worker binaries changed")
        for diags in transcript(log, inputs):
            clean(diags)
        for index, (label, step, _) in enumerate(seq):
            if step in ("warmup", "setup"):
                continue
            case = f"{label}/{step}" if by_direction else label
            blocks = groups.setdefault((case, name), [[] for _ in orders])
            blocks[run["block"]].append(log["elapsed_ns"][index] / 1e6)
    check(len(set(binaries.values())) == len(binaries), "expected different worker binaries")
    print("case build n min_ms median_ms p90_ms max_ms block_medians_ms")
    for (case, name), blocks in sorted(groups.items()):
        check(all(len(b) == (samples // 2 if by_direction else samples) for b in blocks), "block size")
        xs = sorted(x for b in blocks for x in b)
        p90 = xs[(9 * len(xs) - 1) // 10]
        stats = [min(xs), statistics.median(xs), p90, max(xs), *map(statistics.median, blocks)]
        print(case, name, len(xs), *(f"{v:.3f}" for v in stats))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", choices=("stock", "context", "shared", "all", "visibility", "timing"))
    parser.add_argument("records", nargs="+", type=Path)
    parser.add_argument("--by-direction", action="store_true", help="Separate edits and undos")
    args = parser.parse_args()
    for path in args.records:
        if args.policy == "timing":
            with gzip.open(path, "rt", encoding="utf-8") as f:
                bench_check(json.load(f), args.by_direction)
        else:
            obj = json.loads(path.read_text())
            if "edit" in obj["rows"][0]:
                probe_check(obj, args.policy)
            else:
                aux_check(obj, args.policy)
        print(f"{path.name} PASS ({args.policy})")
