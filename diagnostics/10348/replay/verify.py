#!/usr/bin/env python3
"""Audit saved LSP messages offline. Compare exact observed diagnostics to a named profile."""

import argparse
from copy import deepcopy
import json
from pathlib import Path

from replay import check_reference, digest, errors, full, plan


def require(condition, label):
    if not condition:
        raise ValueError(label)


def apply(text, edit):
    """Reapply a received single edit independently of the producer's diff algorithm."""
    if "range" not in edit:
        return edit["text"]

    def offset(pos):
        lines = text.split("\n")
        i, j = pos["line"], pos["character"]
        require(text.isascii() and 0 <= i < len(lines) and 0 <= j <= len(lines[i]), "bad offset")
        return sum(len(line) + 1 for line in lines[:i]) + j

    a, b = map(offset, (edit["range"]["start"], edit["range"]["end"]))
    require(a <= b, "inverted range")
    return text[:a] + edit["text"] + text[b:]


def decode(log, texts, whole=False):
    """Rebuild each document and close its diagnostic window at the matching wait response."""
    versions = []
    text, active, wait = None, None, None
    publication = None
    shutdown = False
    ids = set()
    require(log["exit"] == 0 and not log["stderr"], "server exit or stderr")
    for event in log["events"]:
        if shutdown:
            break
        sent = event.get("send", {})
        got = event.get("recv", {})
        method = sent.get("method")
        if method in ("textDocument/didOpen", "textDocument/didChange"):
            require(active is None, "overlapping versions")
            doc = sent["params"]["textDocument"]
            version = len(versions) + 1
            active = {"uri": log["uri"], "version": version}
            require(all(doc[k] == v for k, v in active.items()), "wrong document")
            if method == "textDocument/didOpen":
                require(version == 1, "reopen")
                text = doc["text"]
            else:
                require(version > 1, "missing open")
                edit, = sent["params"]["contentChanges"]
                require(("range" not in edit) == whole, "wrong edit mode")
                text = apply(text, edit)
            require(text == texts[version - 1], "wrong edit")
        elif method == "textDocument/waitForDiagnostics":
            require(active and sent["params"] == active and wait is None, "wrong barrier")
            wait = sent["id"]
            require(wait is not None and wait not in ids, "invalid id")
            ids.add(wait)
        elif got.get("method") == "textDocument/publishDiagnostics":
            p = got["params"]
            require(active and all(p[k] == v for k, v in active.items()), "wrong publication")
            require(not p.get("isIncremental"), "incremental diagnostics")
            publication = p["diagnostics"]
        elif wait is not None and "method" not in got and got.get("id") == wait:
            require(got.get("result") == {} and "error" not in got, "wait failed")
            require(isinstance(publication, list), "missing diagnostics")
            versions.append(publication)
            active = wait = publication = None
        elif method == "shutdown":
            shutdown = True
    require(shutdown and active is None and len(versions) == len(texts), "incomplete session")
    if "worker_pid_and_start_ticks" in log:
        ids = log["worker_pid_and_start_ticks"]
        require(len(ids) == len(texts) and all(i == ids[0] for i in ids), "worker changed")
    return versions


def affected(label, v, fresh, references):
    """Only the identified header errors may be absent or stale."""
    local = errors(references["public"]["final"])
    if (label == "range-add" and v in (2, 3)) or (label, v) in (("full-add", 2), ("keys-add", 8)):
        return [d for d in fresh if d not in local]
    if ((label == "range-remove" and v in (2, 3)) or (label, v) == ("full-remove", 2)
            or (label == "keys-remove" and v > 1)):
        return fresh + local
    if label.startswith("issue-"):
        collect = [d for d in errors(references["issue-mid"]["final"]) if "CollectM" in d["message"]]
        if (label, v) == ("issue-two-step", 3):
            return fresh + collect
        if (label, v) == ("issue-delete-end", 2):
            return [d for d in fresh if d not in collect]
    return fresh


def negative_checks(log, texts):
    passed = []
    for tag in ("wrong URI", "wrong version", "partial", "missing", "failed wait", "wrong text"):
        sample = deepcopy(log)
        events = sample["events"]
        pubs = [e for e in events if e.get("recv", {}).get("method") == "textDocument/publishDiagnostics"
                and e["recv"]["params"]["version"] == 2]
        if tag == "missing":
            sample["events"] = [e for e in events if e not in pubs]
        elif tag == "failed wait":
            target = next(e["recv"] for e in events if "result" in e.get("recv", {}) and e["recv"]["id"] == 3)
            target["error"] = {"code": -1}
        elif tag == "wrong text":
            edit = next(e["send"] for e in events if e.get("send", {}).get("method") == "textDocument/didChange")
            edit["params"]["contentChanges"][0]["text"] = "private "
        else:
            params = pubs[-1]["recv"]["params"]
            params.update({"wrong URI": {"uri": "file:///other.lean"}, "wrong version": {"version": 1},
                           "partial": {"isIncremental": True}}[tag])
        try:
            decode(sample, texts)
        except ValueError:
            passed.append(tag)
        else:
            raise ValueError(f"accepted corruption: {tag}")
    return passed


def audit(directory, issue, profile):
    raw = json.loads((directory / "raw.json").read_text(encoding="utf-8"))
    summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    require(raw["driver_sha256"] == digest(Path(__file__).with_name("replay.py")), "driver hash")
    states, counts, histories = plan(issue)
    references, trials = raw["references"], raw["trials"]
    require(states == raw["states"] and states.keys() == references.keys(), "wrong fixture set")
    require(histories.keys() == trials.keys(), "wrong history set")
    require(raw["cli_args"] == ["-j1", "--json", "Test.lean"] and raw["server_args"] == ["--server"],
            "command line")
    if raw["os"] == "Linux":
        binaries = references["plain"]["lsp"]["worker_sha256"]
        require(binaries.get("lean") == raw["launcher_sha256"], "mismatched executable")
        workers = set()
        for entry in [*references.values(), *trials.values()]:
            log = entry["lsp"]
            require(log["worker_sha256"] == binaries and log["worker_pid_and_start_ticks"], "worker evidence")
            identity = tuple(log["worker_pid_and_start_ticks"][0])
            require(identity not in workers, "worker shared between sessions")
            workers.add(identity)
    for name, entry in references.items():
        fresh, = decode(entry["lsp"], [states[name]])
        require(fresh == entry["final"], "fresh diagnostic extraction")
        require(not entry["cold"]["stderr"], "CLI stderr")
        reason = check_reference(name, entry["cold"], fresh, counts[name])
        require(reason is None, f"{name}: {reason}")
    rows = []
    for label, names in histories.items():
        trial = trials[label]
        require(trial["states"] == names, label)
        texts = [states[s] for s in names]
        ds = decode(trial["lsp"], texts, label.startswith("full-"))
        require(ds == trial["final"], f"{label}: diagnostic extraction")
        for v, (state, actual) in enumerate(zip(names, ds), 1):
            fresh = references[state]["final"]
            target = fresh if profile == "fixed" else affected(label, v, fresh, references)
            require(full(actual) == full(target), f"{label} v{v}: unexpected {profile} profile")
            rows.append(dict(history=label, version=v, state=state, fresh_errors=len(errors(fresh)),
                             observed_errors=len(errors(actual)), match=full(fresh) == full(actual)))
    mismatches = sum(not r["match"] for r in rows)
    expected = dict(version=raw["version"], reference_failures=[], rows=rows, mismatches=mismatches)
    require(summary == expected, "inconsistent summary")
    tests = negative_checks(trials["range-add"]["lsp"], [states[s] for s in histories["range-add"]])
    print(f"{directory.name} matched {profile}, {len(states)} references, {len(rows)} versions, "
          f"{mismatches} mismatches. Rejected {', '.join(tests)}.")
    return {name: (entry["cold"], full(entry["final"])) for name, entry in references.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect", choices=("affected", "fixed"), required=True)
    parser.add_argument("--issue", type=Path, help="same snippet as in replay.py")
    parser.add_argument("--baseline", type=Path, help="affected run with identical CLI and fresh LSP references")
    parser.add_argument("directories", nargs="+", type=Path)
    args = parser.parse_args()
    baseline = audit(args.baseline, args.issue, "affected") if args.baseline else None
    for path in args.directories:
        refs = audit(path, args.issue, args.expect)
        if baseline:
            require(refs == baseline, f"{path}: references differ from baseline")
            print("Baseline CLI and fresh diagnostics match.")
