"""Recount archived diagnostics across versions. Does not import either driver."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent


def read(group, version):
    return json.loads((ROOT / group / f"{version}.json").read_text(encoding="utf8"))


def check(truth, hint):
    if not truth:
        raise ValueError(hint)


def digest(text):
    return sha256(text.encode()).hexdigest()


def build(row, key):
    check(row["command"] == ["lake", "build", key], key)
    pattern = rf"^error: {re.escape(key)}\.lean:(\d+):(\d+): (.+)$"
    errors = [(int(l), int(c), m) for l, c, m in re.findall(pattern, row["output"], flags=re.M)]
    check(row["exit"] == int(bool(errors)), (key, row["output"]))
    if not errors:
        check("Build completed successfully" in row["output"], key)
    return errors


def server(row, key, version=1):
    publication = row["publishDiagnostics"]
    address = {"uri": publication["uri"], "version": version}
    check(address["uri"].endswith("/" + key + ".lean") and publication["version"] == version, address)
    check(row["fileProgress"] == {"processing": [], "textDocument": address}, key)
    check(row["waitForDiagnostics"] == {"params": address, "result": {}}, key)
    check(row["publication_sizes"][-1] == len(publication["diagnostics"]), key)
    errors = []
    for d in publication["diagnostics"]:
        check(d["severity"] in {1, 2, 3, 4}, d)
        if d["severity"] == 1:
            start = d["range"]["start"]
            errors.append((start["line"]+1, start["character"], d["message"].splitlines()[0]))
    return errors


def compare(label, pairs):
    out = Counter()
    details = []
    for k, (lake, lsp) in pairs.items():
        c = ("same rejection" if lake else "both accept") if lake == lsp else (
            "different rejection" if lake and lsp else "Lake rejects alone" if lake else "server rejects alone")
        out[c] += 1
        if lake != lsp:
            details.append(f"{k} ({c})")
    print(f"{label} | {len(pairs)} pairs | {dict(out)}")
    if details:
        print("  " + ", ".join(details))


def history():
    reports = [read("history", day) for day in ("oct15", "oct16")]
    old, new = reports
    for key in ("base", "cases", "lakefile.toml"):
        check(old[key] == new[key], key)
    cases = {k: digest(v) for k, v in old["cases"].items()}
    check(len(cases) == 10, cases)
    window = []
    for d in reports:
        check(cases.keys() == d["builds"].keys() == d["servers"].keys(), d["tag"])
        pairs = {}
        for k, h in cases.items():
            b, s = d["builds"][k], d["servers"][k]
            check(h == b["sha256"] == s["sha256"] and s["exit"] == 0, k)
            pairs[k] = build(b, k), server(s, k)
        compare(d["tag"], pairs)
        window.append(pairs)
    changes = [(key, side) for key in cases for i, side in enumerate(("Lake", "server"))
               if window[0][key][i] != window[1][key][i]]
    print(f"Changed endpoints {len(changes)}/{2*len(cases)} | {changes}")
    for label in ("rc", "feb"):
        lake, lsp = read("lake", label), read("server", label)
        check(len(lake["results"]) == len(lsp["results"]) == 6, label)
        for r in lake["results"] + lsp["results"]:
            check(r["sha256"] == cases[r["module"]], r["module"])
        for k, v in old["base"].items():
            check(digest(v) == lake["dependencies"][k] == lsp["dependencies"][k], k)
    print("October sources match six report-era consumers and three shared dependencies.")
    return cases


def order(labels):
    reference = None
    for label in labels:
        d = read("imports", label + "-order")
        probe = "constant={(← getEnv).contains `order12732}"
        sources = {r["name"]: r["source"].replace(probe, "data={m.hasData}") for r in d["results"]}
        inputs = (d["config"], d["sources"], sources)
        if reference is None:
            reference = inputs
        check(len(sources) == 6 and inputs == reference, label)
        pairs, changed, reversed_order = {}, [], []
        for r in d["results"]:
            k = r["name"]
            a = r["lake_diagnostics"]
            b = [(m["severity"], m["message"]) for m in r["lsp_diagnostics"]]
            le = [m for level, m in a if level == "error"]
            se = [m for level, m in b if level == 1]
            check(r["exit"] == int(bool(le)), k)
            pairs[k] = le, se
            seqs = []
            for messages, info_level in ((a, "info"), (b, 3)):
                trace, = [m for level, m in messages if level == info_level and m.startswith("SEQUENCE ")]
                check(trace.endswith(("constant=true runtime=true", "data=true runtime=true")), trace)
                seqs.append(trace.split()[1].split("/"))
            if seqs[0] != seqs[1]:
                changed.append(k)
            if len({seq.index("Witness") < seq.index("Watcher") for seq in seqs}) == 2:
                reversed_order.append(k)
        compare(label + " order controls", pairs)
        print(f"  Different module sequence {changed} | Witness/Watcher swapped {reversed_order}")


def core(label, historical):
    left, right = read("lake", label), read("server", label)
    for key in ("toolchain", "lean", "lake", "dependencies", "configs"):
        check(left[key] == right[key], key)
    original = read("review", label + "-original")
    evidence = read("evidence/" + label, "receipt")
    single_root = read("lake", "single-" + label)
    check(left["toolchain"] == original["toolchain"] == evidence["compiler"] == single_root["toolchain"],
          label + " core, original, CTest and single-root runs must use the same build")
    check(original["profile"] == evidence["profile"] == label, label)
    lake = {(r["mode"], r["module"]): r for r in left["results"]}
    lsp = {(r["mode"], r["module"]): r for r in right["results"]}
    check(len(left["results"]) == len(right["results"]) == len(lake) == len(lsp) == 54, label)
    check(lake.keys() == lsp.keys() and len(right["edits"]) == 30, label)
    cells = {}
    for mode in ("ir", "native"):
        pairs = {}
        for k, b in lake.items():
            if k[0] != mode:
                continue
            name, s = k[1], lsp[k]
            check(b["sha256"] == s["sha256"] == historical.get(name, b["sha256"]), k)
            pair = build(b, name), server(s, name)
            pairs[name] = pair
            cells[k] = b["sha256"], pair
        check(len(pairs) == 27 and historical.keys() <= pairs.keys(), mode)
        compare(f"{label} {mode} fresh", pairs)
        edited = {}
        for i, row in enumerate([r for r in right["edits"] if r["mode"] == mode], 1):
            name = row["module"]
            check(row["version"] == i and row["sha256"] == lake[(mode, name)]["sha256"], name)
            edited[f"v{i}/{name}"] = pairs[name][0], server(row, "Baz", i)
        check(len(edited) == 15, mode)
        compare(f"{label} {mode} versions", edited)
        print("  Buffer results differing from a fresh server",
              [key for key, pair in edited.items() if pair != pairs[key.split("/")[1]]])
    return left["toolchain"], cells


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core", nargs="*", choices=["base", "patched"], default=[])
    p.add_argument("--order", nargs="*", choices=["base", "patched"], default=[])
    opts = p.parse_args()
    old = history()
    order(["rc", "feb", "nightly", *opts.order])
    runs = {label: core(label, old) for label in opts.core}
    if len(runs) == 2:
        (stock, before), (patched, after) = runs["base"], runs["patched"]
        check(stock["lib/lean/libleanshared.so"] != patched["lib/lean/libleanshared.so"], "identical libraries")
        check(before.keys() == after.keys(), "changed denominator")
        check(all(before[k][0] == after[k][0] for k in before), "changed files")
        for i, side in enumerate(("Lake", "server")):
            print(side, "changes", [k for k in before if before[k][1][i] != after[k][1][i]])
