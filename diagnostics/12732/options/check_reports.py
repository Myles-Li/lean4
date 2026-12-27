"""Cross-check two complete UI reports. Run from the directory containing probe.py.

SPDX-License-Identifier: MIT
"""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re

from probe import assess, CASES, CHECKS, files, KEYS, PREFIXES, SETTINGS


def require(test, message):
    if not test:
        raise ValueError(message)


def read_report(path):
    report = json.loads(path.read_text())
    require(report["expectation"] in {"baseline", "parity"}, "Expected a classified report")
    require(not report["failures"], "Probe recorded failures")
    check(report)
    return report


def check(report):
    expected_inputs = {name: sha256(text.encode()).hexdigest()
                       for name, text in files(report["mode"]).items()}
    require(report["sources"] == expected_inputs, "Source digests differ from generated inputs")
    bad = assess(report, report["expectation"])
    require(not bad, str(bad))
    rows = []
    for case in report["cases"]:
        module = case["module"]
        require(case["import"] == CASES[module], "Wrong import")
        require(set(case["items"]) <= set(KEYS), "Unexpected completion in filtered report")
        batch = {}
        for header in case["lake_error_headers"]:
            m = re.search(rf"{module}\.lean:(\d+):\d+: (.*)", header)
            require(m is not None, header)
            batch[int(m[1])] = m[2]
        server = {e["line"]: e["message"] for e in case["lsp_errors"]}
        require(len(server) == len(case["lsp_errors"]), "Duplicate diagnostics")
        require(len(batch) == len(case["lake_error_headers"]), "Duplicate Lake errors")
        for side, messages in enumerate((batch, server)):
            expected_tail = {i: f"Unknown option `{prefix}`"
                             for i, prefix in enumerate(PREFIXES, start=4 + len(SETTINGS))}
            for i, name in enumerate(CHECKS, start=4 + len(SETTINGS) + len(PREFIXES)):
                if case["checks_lake_lsp"][name][side] != "accepted":
                    expected_tail[i] = f"Unknown identifier `{name}`"
            tail = {i: s for i, s in messages.items() if not 4 <= i < 4 + len(SETTINGS)}
            require(tail == expected_tail, f"Unexpected errors outside settings: {tail}")
        for line, row in enumerate(case["rows"], start=4):
            key, val = row["option"], row["value"]
            for messages, state in [(server, "lsp"), (batch, "lake")]:
                msg = messages.get(line, "")
                if row[state] == "unknown":
                    require(msg == f"Unknown option `{key}`", f"{module}:{line} {state}: {msg}")
                elif row[state] == "mistyped":
                    require(msg.startswith("set_option value type mismatch:"), f"Wrong error: {msg}")
                    if state == "lsp":
                        require("Bool" in msg and "Nat" in msg and key in msg, msg)
                else:
                    require(row[state] == "accepted" and not msg, f"False acceptance: {msg}")
            if row["option_hover"]:
                require(KEYS[key] in row["hover"], f"Hover: {key}")
            else:
                require(row["hover"] in {"", "<generic set_option command help>"}, f"Hover: {key}")
            if row["offered"]:
                item = case["items"][key]
                idx = int(key == "pp.universes")
                pos = 3 + len(SETTINGS) + idx
                span = {"start": {"line": pos, "character": 11},
                        "end": {"line": pos, "character": 11 + len(PREFIXES[idx])}}
                require(item["textEdit"] == {"insert": span, "replace": span, "newText": key},
                        f"Wrong completion: {key}")
                require(item["kind"] == 10 and KEYS[key] in item["detail"], f"Wrong detail: {key}")
                require(item["detail"].startswith("(true), "), f"Wrong value in completion: {key}")
            expected = row["lake"] != "unknown"
            if row["lsp"] != row["lake"] or row["offered"] != expected or row["option_hover"] != expected:
                rows.append([module, key, val])
    require(rows == report["discrepancies"], "Incorrect discrepancy list")


def totals(report):
    rows = [r for c in report["cases"] for r in c["rows"]]
    unique = [r for r in rows if r["value"] == "true"]
    return {
        "setting_rows": len(rows),
        "diagnostic_differences": sum(r["lake"] != r["lsp"] for r in rows),
        "hover_differences": sum((r["lake"] != "unknown") != r["option_hover"] for r in rows),
        "distinct_file_keys": len(unique),
        "completion_differences": sum((r["lake"] != "unknown") != r["offered"] for r in unique),
        "completion_requests": 2 * len(report["cases"]),
        "completion_matches_for_known_keys": sum(
            r["lake"] != "unknown" and r["offered"] for r in unique),
    }


def exercise(report):
    corruptions = {
        "worker": lambda s: s["cases"][0].update(worker=None),
        "sources": lambda s: s.update(sources={}),
        "marker": lambda s: s["cases"][1]["items"]["z12732Key"].update(detail="(true), nonsense"),
        "extra error": lambda s: s["cases"][0]["lsp_errors"].append({"line": 99, "message": "bad"}),
        "wrong hover": lambda s: s["cases"][1]["rows"][0].update(hover="DESC Arbitrary matter"),
    }
    for field in ("lake", "lsp", "offered", "option_hover", "hover", "option"):
        value = False if field in {"offered", "option_hover"} else "wrong"
        corruptions[field] = lambda s, k=field, v=value: s["cases"][1]["rows"][0].update({k: v})
    for field, modify in corruptions.items():
        sample = deepcopy(report)
        modify(sample)
        try:
            check(sample)
        except ValueError:
            continue
        raise RuntimeError(f"Missed mutation of {field}")
    return len(corruptions)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ir", type=Path)
    p.add_argument("native", type=Path)
    p.add_argument("--self-test", action="store_true")
    args = p.parse_args()
    ir, native = map(read_report, (args.ir, args.native))
    require(ir["mode"] == "ir" and native["mode"] == "native", "Wrong modes")
    for key in ("lean", "lake", "expectation"):
        require(ir[key] == native[key], f"Different {key}")
    def sources(r):
        return {k: v for k, v in r["sources"].items() if k.endswith(".lean")}
    require(sources(ir) == sources(native), "Different sources")
    result = {"lean": ir["lean"], "expectation": ir["expectation"],
              "ir": totals(ir), "native": totals(native)}
    if args.self_test:
        result["corruptions_caught"] = exercise(ir) + exercise(native)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
