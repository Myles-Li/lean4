#!/usr/bin/env python3
"""Replay Lean 4 #10348 via stdio. Python 3.10+, standard library only."""

import argparse
from contextlib import contextmanager
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import platform
import queue
import subprocess
import tempfile
import threading
import time


def change(old, new):
    """Return one minimal contiguous edit in LSP UTF-16 coordinates."""
    start = 0
    while start < min(len(old), len(new)) and old[start] == new[start]:
        start += 1
    end, stop = len(old), len(new)
    while end > start and stop > start and old[end - 1] == new[stop - 1]:
        end, stop = end - 1, stop - 1

    def pos(i):
        col = old[old.rfind("\n", 0, i) + 1:i]
        return {"line": old.count("\n", 0, i), "character": len(col.encode("utf-16-le")) // 2}

    return {"range": {"start": pos(start), "end": pos(end)}, "text": new[start:stop]}


def read_messages(pipe, inbox):
    try:
        while True:
            headers = {}
            while True:
                line = pipe.readline()
                if not line:
                    raise EOFError("server closed stdout")
                if not line.strip():
                    break
                key, value = line.split(b":", 1)
                headers[key.lower()] = value.strip()
            inbox.put(json.loads(pipe.read(int(headers[b"content-length"]))))
    except Exception as exc:
        inbox.put(exc)


def diagnostics(events, uri, version):
    """Select only publications in the current update, before the wait response."""
    ds = None
    for event in events:
        msg = event.get("recv", {})
        if msg.get("method") != "textDocument/publishDiagnostics":
            continue
        params = msg["params"]
        if params.get("uri") != uri or params.get("version") != version:
            continue
        if params.get("isIncremental"):
            raise RuntimeError("unexpected incremental diagnostic notification")
        ds = params["diagnostics"]
    if not isinstance(ds, list):
        raise RuntimeError(f"no complete diagnostic publication for {uri} v{version}")
    return ds


def env(lean):
    return dict(os.environ, PATH=str(lean.parent) + os.pathsep + os.environ["PATH"])


@contextmanager
def session(lean: Path, path: Path, log: dict, timeout=90, server_args=(), check_worker=False):
    """One server, one document. Yield update(source, mode) -> all final diagnostics."""
    lean = Path(lean).absolute()
    path = Path(path).absolute()
    uri = path.as_uri()
    events = []
    log.update(uri=uri, events=events, elapsed_ns=[])
    inbox = queue.Queue()
    request_id = 0
    version = 0
    old = None

    def send(**obj):
        message = dict(jsonrpc="2.0", **obj)
        events.append({"send": message})
        data = json.dumps(message, ensure_ascii=False).encode()
        proc.stdin.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
        proc.stdin.flush()

    def request(method, params):
        nonlocal request_id
        request_id += 1
        send(method=method, params=params, id=request_id)
        deadline = time.monotonic() + timeout
        while True:
            try:
                obj = inbox.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty as exc:
                raise TimeoutError(method) from exc
            if isinstance(obj, Exception):
                raise obj
            events.append({"recv": obj})
            if "method" in obj:
                if "id" in obj:
                    if obj["method"] == "workspace/configuration":
                        send(id=obj["id"], result=[None for _ in obj["params"]["items"]])
                    elif obj["method"] == "client/registerCapability":
                        # The isolated directory never changes while the session is open.
                        send(id=obj["id"], result=None)
                    else:
                        send(id=obj["id"], error={"code": -32601, "message": "Method not found"})
                continue
            if obj.get("id") != request_id or "error" in obj:
                raise RuntimeError(f"unexpected response to {method}: {obj}")
            return obj["result"]

    def update(source, mode="range"):
        nonlocal version, old
        version += 1
        doc = {"uri": uri, "version": version}
        if old is None:
            method = "textDocument/didOpen"
            params = {"textDocument": dict(doc, languageId="lean4", text=source)}
        else:
            method = "textDocument/didChange"
            if mode not in ("range", "full"):
                raise ValueError(mode)
            edit = {"text": source} if mode == "full" else change(old, source)
            params = {"textDocument": doc, "contentChanges": [edit]}
        mark = len(events)
        start = time.perf_counter_ns()
        send(method=method, params=params)
        result = request("textDocument/waitForDiagnostics", doc)
        log["elapsed_ns"].append(time.perf_counter_ns() - start)
        if result != {}:
            raise RuntimeError(f"unexpected waitForDiagnostics result {result!r}")
        if check_worker:
            worker_info(proc.pid, uri, log)
        old = source
        return diagnostics(events[mark:], uri, version)

    with tempfile.TemporaryFile() as err, subprocess.Popen(
        [lean, "--server", *server_args], cwd=path.parent, env=env(lean), stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=err
    ) as proc:
        reader = threading.Thread(target=read_messages, args=(proc.stdout, inbox), daemon=True)
        reader.start()
        try:
            request("initialize", {
                "processId": None, "rootUri": path.parent.as_uri(),
                "capabilities": {"textDocument": {"publishDiagnostics": {"versionSupport": True}}},
            })
            send(method="initialized", params={})
            yield update
            request("shutdown", None)
            send(method="exit", params=None)
            proc.stdin.close()
            if proc.wait(timeout=timeout) != 0:
                raise RuntimeError(f"server exit {proc.returncode}")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            reader.join(timeout=1)
            while not inbox.empty():
                obj = inbox.get()
                if not isinstance(obj, Exception):
                    events.append({"recv": obj})
            err.seek(0)
            log.update(exit=proc.returncode, stderr=err.read().decode(errors="replace"))


@lru_cache(maxsize=None)
def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def worker_info(server_pid, uri, log):
    """Check the Linux worker immediately after each barrier."""
    if platform.system() != "Linux":
        return
    children = set()
    for f in Path(f"/proc/{server_pid}/task").glob("*/children"):
        try:
            children.update(f.read_text().split())
        except FileNotFoundError:
            pass
    workers = []
    for pid in children:
        proc = Path("/proc") / pid
        try:
            cmd = (proc / "cmdline").read_bytes().split(b"\x00")
            if b"--worker" in cmd and uri.encode() in cmd:
                workers.append(proc)
        except FileNotFoundError:
            pass
    if len(workers) != 1:
        raise RuntimeError(f"expected one worker for {uri}, got {workers}")
    worker = workers[0]
    identity = (worker.name, (worker / "stat").read_text().rsplit(")", 1)[1].split()[19])
    seen = log.setdefault("worker_pid_and_start_ticks", [])
    seen.append(identity)
    if identity != seen[0]:
        raise RuntimeError("worker restarted during the edit sequence")
    if len(seen) == 1:
        executable = (worker / "exe").resolve()
        libraries = {Path(line.split(None, 5)[5]) for line in (worker / "maps").read_text().splitlines()
                     if "libleanshared" in line and ".so" in line}
        log["worker_sha256"] = {x.name: digest(x) for x in [executable, *sorted(libraries)]}


BASE = """module
abbrev LocalT := Nat
mutual
  def f : LocalT := 0
  def g : Nat := 1
end
#check Nat
"""


def plan(issue):
    """Build text states, edit histories, and independent expected error counts."""
    states, expected, sequences = {}, {}, {}

    def state(name, text, errors):
        if name in states or text in states.values():
            raise ValueError(name)
        states[name] = text
        expected[name] = errors

    def pair(label, start, end):
        sequences[label + "-add"] = [start, end]
        sequences[label + "-remove"] = [end, start]

    keys = []
    for i in range(8):
        name = "plain" if i == 0 else "public" if i == 7 else f"typing-{i}"
        state(name, BASE.replace("def g", "public "[:i] + "def g"), 0 if i == 0 else 1 if i == 7 else 3)
        keys.append(name)

    for name in ("plain", "public"):
        text = states[name]
        body = text.replace(":= 0", ":= 3")
        state(name + "-body", body, expected[name])
        state(name + "-renamed", body.replace("def f", "def z"), expected[name])
        state(name + "-exposed", text.replace("abbrev", "public abbrev"), 0)
        state(name + "-body-only", text.replace("LocalT := 0", "Nat := (0 : LocalT)"), 0)

    state("first-public", BASE.replace("def f", "public def f"), 1)
    state("bad-value", BASE.replace(":= 1", ":= false"), 1)
    pair("range", "plain", "public")
    pair("full", "plain", "public")
    sequences["keys-add"] = keys
    sequences["keys-remove"] = keys[::-1]
    sequences["range-add"] += ["public-body", "public-renamed"]
    sequences["range-remove"] += ["plain-body", "plain-renamed"]
    pair("exposed", "plain-exposed", "public-exposed")
    pair("body-only", "plain-body-only", "public-body-only")
    pair("first", "plain", "first-public")
    sequences["type-error"] = ["plain", "bad-value", "plain"]

    if issue is not None:
        # First snippet in hargoniX's https://github.com/leanprover/lean4/issues/10348
        initial = issue.read_text(encoding="utf-8").rstrip("\n") + "\n"
        if hashlib.sha256(initial.encode()).hexdigest() != "fa47d39cbeeaa719a4eaf1e1d1e4dd4fe3e226550ee19e1027161d8e52ea4e1e":
            raise ValueError("--issue expects the original first Lean block, without Markdown fences")
        mid = initial.replace("partial def collectConst ", "mutual\n\npartial def collectConst ")
        final = mid.replace("public partial def", "end\n\npublic partial def")
        if hashlib.sha256(final.encode()).hexdigest() != "ed44d7dbe373014819013f55b2504644e7c056d48ae99c5fb6a67c60f1797eb1":
            raise ValueError("computed final text differs from the second Lean block in #10348")
        state("issue-initial", initial, 0)
        state("issue-mid", mid, 3)
        state("issue-final", final, 0)
        sequences["issue-two-step"] = ["issue-initial", "issue-mid", "issue-final"]
        sequences["issue-direct"] = ["issue-initial", "issue-final"]
        sequences["issue-delete-end"] = ["issue-final", "issue-mid", "issue-final"]
    return states, expected, sequences


def cli_signature(ds):
    def pos(d):
        # All test inputs are ASCII.
        return (d["line"] - 1, d["column"])

    levels = {"error": 1, "warning": 2, "information": 3}
    return sorted((levels[d["severity"]], pos(d["pos"]), pos(d["endPos"] or d["pos"]), d["data"])
                  for d in ds if not d["isSilent"])


def lsp_signature(ds):
    def pos(d):
        return (d["line"], d["character"])

    return sorted((d["severity"], pos(d["fullRange"]["start"]), pos(d["fullRange"]["end"]), d["message"])
                  for d in ds)


def full(ds):
    return sorted(json.dumps(d, sort_keys=True) for d in ds)


def errors(ds):
    return [d for d in ds if d["severity"] == 1]


def check_reference(name, cold, fresh, expected):
    cli = [json.loads(line) for line in cold["stdout"].splitlines()]
    if cold["exit"] != int(expected > 0) or len(errors(fresh)) != expected:
        return "unexpected exit status or error count"
    if cli_signature(cli) != lsp_signature(fresh):
        return "cold CLI and fresh LSP differ"
    if not name.startswith("issue-") and not any(
        d["severity"] == 3 and d["message"] == "Nat : Type" for d in fresh
    ):
        return "missing end-of-file information diagnostic"
    if name in ("public", "public-body", "public-renamed", "first-public"):
        error = errors(fresh)[0]
        if not (error["range"]["start"]["line"] == 3 and
                "Unknown identifier" in error["message"] and "LocalT" in error["message"]):
            return "missing LocalT error on first header"
    if name == "bad-value" and "Type mismatch" not in errors(fresh)[0]["message"]:
        return "missing genuine body error"
    if name == "issue-mid" and sum("CollectM" in d["message"] for d in errors(fresh)) != 2:
        return "expected two CollectM errors in the incomplete issue state"
    return None


def run(options, path, evidence):
    lean = options.lean.absolute()
    version = subprocess.check_output([lean, "--version"], cwd=path.parent, env=env(lean), text=True)
    print(version.strip(), flush=True)
    states, expected, sequences = plan(options.issue)
    cli_args = ["-j1", "--json", path.name]
    references, trials = {}, {}
    evidence.update(version=version, python=platform.python_version(), os=platform.system(),
                    driver_sha256=digest(Path(__file__)), launcher_sha256=digest(lean),
                    cli_args=cli_args, server_args=["--server"], states=states,
                    references=references, trials=trials)
    failures = []
    for name, text in states.items():
        path.write_text(text, encoding="utf-8")
        cold = subprocess.run([lean, *cli_args], cwd=path.parent, env=env(lean),
                              capture_output=True, text=True, timeout=90)
        entry = references[name] = {
            "cold": {"exit": cold.returncode, "stdout": cold.stdout, "stderr": cold.stderr},
            "lsp": {},
        }
        with session(lean, path, entry["lsp"], check_worker=True) as update:
            fresh = entry["final"] = update(text)
        failure = check_reference(name, entry["cold"], fresh, expected[name])
        if failure:
            failures.append((name, failure))
    print(f"{len(states)} CLI / fresh LSP pairs, {len(failures)} reference failures", flush=True)
    rows = []
    for label, names in sequences.items():
        path.write_text(states[names[0]], encoding="utf-8")
        trial = trials[label] = {"states": names, "lsp": {}, "final": []}
        with session(lean, path, trial["lsp"], check_worker=True) as update:
            for v, name in enumerate(names, 1):
                observed = update(states[name], "full" if label.startswith("full-") else "range")
                trial["final"].append(observed)
                fresh = references[name]["final"]
                rows.append(dict(history=label, version=v, state=name,
                                 fresh_errors=len(errors(fresh)), observed_errors=len(errors(observed)),
                                 match=full(fresh) == full(observed)))
        print(label.ljust(18), " ".join(
            f"{r['observed_errors']}/{r['fresh_errors']}" + ("" if r["match"] else "*")
            for r in rows[-len(names):]), flush=True)
    if platform.system() == "Linux":
        for name, entry in {**references, **trials}.items():
            worker = entry["lsp"]["worker_sha256"]
            if evidence["launcher_sha256"] not in worker.values():
                failures.append((name, "worker differs from the launcher, use the direct Lean binary"))
            if worker != references["plain"]["lsp"]["worker_sha256"]:
                failures.append((name, "inconsistent Lean worker binaries or libraries"))
    summary = {"version": version, "reference_failures": failures, "rows": rows,
               "mismatches": sum(not r["match"] for r in rows)}
    print(f"{summary['mismatches']} mismatches in {len(rows)} document versions")
    if failures:
        print(failures)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", type=Path, required=True, help="path to the Lean executable")
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    parser.add_argument("--issue", type=Path, help="first Lean snippet from #10348")
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    evidence = {}
    try:
        with tempfile.TemporaryDirectory(prefix="replay-10348-") as work:
            summary = run(args, Path(work) / "Test.lean", evidence)
    finally:
        (args.out / "raw.json").write_text(json.dumps(evidence, ensure_ascii=False) + "\n", encoding="utf-8")
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if summary["reference_failures"]:
        return 2
    return int(summary["mismatches"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
