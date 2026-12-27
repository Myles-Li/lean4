#!/usr/bin/env python3
"""Run an independent Lake and LSP check of leanprover/lean4#12732 on Linux."""
import argparse
import hashlib
import json
import os
import platform
import re
import signal
import statistics
import subprocess
import tempfile
import time
from pathlib import Path


FILES = {
    "lakefile.toml": 'name = "optionAudit"\n[[lean_lib]]\nname = "Probe"\n',
    "Probe/Flag.lean": """module
public import Lean
/-- Test the effect of a Boolean option. -/
public meta register_option audit12732Flag : Bool := {
  defValue := false
  descr := "A flag for independent checks"
}
""",
    "Probe/Mid.lean": "module\nimport Probe.Flag\n",
}
SET = "set_option audit12732Flag true\n"
ON = """run_cmd do
  unless (← Lean.getOptions).getBool `audit12732Flag false do
    throwError "The flag did not take effect"
"""
HIDDEN = "import Probe.Mid\n"
META = "meta import Probe.Mid\n"
NAME = "#check audit12732Flag\n"
# Each expected diagnostic is paired with its 1-based source line.
UNKNOWN = "Unknown option `audit12732Flag`"
UNBOUND = "Unknown identifier `audit12732Flag`"
CASES = {
    "private": (HIDDEN + SET, [(3, UNKNOWN)]),
    "meta": (META + SET, []),
    "private-name": (HIDDEN + NAME, [(3, UNBOUND)]),
    "meta-name": (META + NAME, [(3, UNBOUND)]),
    "direct": ("import Probe.Flag\n" + SET + ON + NAME, []),
    "missing": (HIDDEN + "set_option audit12732Missing true\n",
                [(3, "Unknown option `audit12732Missing`")]),
    "meta-value": (META + "import Lean\n" + SET + ON, []),
    "meta-repeated": (META + "import Lean\n" +
                      ("set_option audit12732Flag false\n" + SET) * 64 + ON, []),
}
TARGET = "Probe/Check.lean"
BUILD = ["lake", "build", "+Probe.Check"]
SERVE = ["lake", "serve"]


def require(ok, detail):
    if not ok:
        raise RuntimeError(detail)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def launch_lsp(project, env, source):
    """Use one fresh server and one version. No incremental diagnostic support."""
    uri = (project / TARGET).as_uri()
    document = {"uri": uri, "version": 1}
    updates = []

    def send(**packet):
        if "params" in packet and packet["params"] is None:
            del packet["params"]
        data = json.dumps(dict(jsonrpc="2.0", **packet)).encode()
        proc.stdin.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
        proc.stdin.flush()

    def request(i, method, params):
        send(id=i, method=method, params=params)
        while True:
            headers = {}
            while True:
                line = proc.stdout.readline()
                require(line, f"Unexpected EOF during {method}")
                if not line.strip():
                    break
                key, value = line.split(b":", 1)
                headers[key.lower()] = value
            msg = json.loads(proc.stdout.read(int(headers[b"content-length"])))
            if "method" not in msg:
                require(msg.get("id") == i and "result" in msg, msg)
                return msg["result"]
            if "id" in msg:
                answer = None
                if msg["method"] == "workspace/configuration":
                    answer = [None] * len(msg["params"]["items"])
                send(id=msg["id"], result=answer)
            if msg["method"] == "textDocument/publishDiagnostics":
                p = msg["params"]
                if p["uri"] == uri:
                    require(p.get("version") == 1 and not p.get("isIncremental"), p)
                    updates.append(p["diagnostics"])

    with tempfile.TemporaryFile(dir=project) as err:
        start = time.perf_counter_ns()
        proc = subprocess.Popen(SERVE, cwd=project, env=env, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=err, start_new_session=True)
        try:
            signal.alarm(90)
            init = request(1, "initialize", {"rootUri": project.as_uri(),
                                             "processId": os.getpid(), "capabilities": {}})
            send(method="initialized", params={})
            send(method="textDocument/didOpen",
                 params={"textDocument": dict(document, text=source, languageId="lean4")})
            barrier = request(2, "textDocument/waitForDiagnostics", document)
            ms = (time.perf_counter_ns() - start) / 1e6
            require(updates, "No publishDiagnostics for this document")
            final = updates[-1]
            count = len(updates)
            request(3, "shutdown", None)
            send(method="exit", params=None)
            proc.stdin.close()
            rc = proc.wait(timeout=15)
            require(rc == 0, f"Server exited with status {rc}")
            err.seek(0)
            return dict(ms=ms, rc=rc, uri=uri, version=document["version"], updates=count,
                        server=init.get("serverInfo"), barrier=barrier, final=final,
                        stderr=err.read().decode(errors="replace"))
        except BaseException:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            err.seek(0)
            print(err.read().decode(errors="replace"), flush=True)
            raise
        finally:
            signal.alarm(0)
            proc.stdout.close()
            proc.stdin.close()


def run(project, env, command):
    start = time.perf_counter_ns()
    r = subprocess.run(command, cwd=project, env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=90, text=True)
    ms = (time.perf_counter_ns() - start) / 1e6
    return dict(ms=ms, rc=r.returncode, output=r.stdout)


def setup(root, prefix):
    root.mkdir()
    (root / "Probe").mkdir()
    for name, contents in FILES.items():
        (root / name).write_text(contents)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("LEAN_", "LAKE_"))}
    env.update(PATH=str(prefix / "bin") + ":" + env["PATH"], LEAN_SYSROOT=str(prefix),
               LEAN_NUM_THREADS="2", TMPDIR=str(root), NO_COLOR="1")
    metadata = {}
    for name in ["lean", "lake"]:
        binary = prefix / "bin" / name
        metadata[name + "_sha256"] = sha(binary.read_bytes())
        result = run(root, env, [name, "--version"])
        require(result["rc"] == 0, result)
        metadata[name] = result["output"].strip()
    prebuild = run(root, env, ["lake", "build", "+Probe.Mid"])
    require(prebuild["rc"] == 0, prebuild)
    chosen = run(root, env, ["lake", "env", "lean", "--print-prefix"])
    require(chosen["rc"] == 0 and Path(chosen["output"].strip()).samefile(prefix), chosen)
    return env, dict(metadata, prebuild=prebuild)


def verify(row):
    case, serial = row["case"], row["serial"]
    require(row["label"] in ("stock", "candidate"), row["label"])
    src, build_errors = CASES[case]
    source = "module\n" + src + f"#check {12732000 + serial}\n"
    require(sha(source.encode()) == row["source_sha256"], "Source hash mismatch")
    editor_errors = [] if case == "private" and row["label"] == "stock" else build_errors
    sentinel = f"{12732000 + serial} : Nat"
    end_line = src.count("\n") + 2
    b = row["build"]
    require(b["rc"] == int(bool(build_errors)), b)
    log = re.sub(r"\x1b\[[0-9;]*m", "", b["output"])
    matches = re.findall(r"error: [^\n]*?Check\.lean:(\d+):\d+: (.*)", log)
    require([(int(i), m) for i, m in matches] == build_errors, b)
    require(re.search(rf"info: [^\n]*?Check\.lean:{end_line}:\d+: {sentinel}\b", log), b)
    server = row["lsp"]
    require(server["rc"] == 0 and server["version"] == 1 and server["updates"] > 0
            and server["uri"].endswith("/" + TARGET) and server["barrier"] == {}
            and "falling back to plain" not in server["stderr"], server)
    diagnostics = server["final"]
    failures = [(d["range"]["start"]["line"] + 1, d["message"].strip())
                for d in diagnostics if d["severity"] == 1]
    require(failures == editor_errors, diagnostics)
    require(any(d["severity"] == 3 and d["range"]["start"]["line"] == end_line - 1 and
                d["message"].strip() == sentinel for d in diagnostics), diagnostics)


def summarize(rows):
    summary = {}
    for case in ("private", "meta-repeated"):
        for op in ("build", "lsp"):
            timings = {k: [r[op]["ms"] for r in rows if r["label"] == k and
                           r["case"] == case and r["round"] > 0] for k in ("stock", "candidate")}
            if not timings["candidate"]:
                continue
            timings["candidate_minus_stock"] = [b - a for a, b in zip(
                timings["stock"], timings["candidate"], strict=True)]
            summary[case + "/" + op] = {
                k: dict(n=len(v), median=statistics.median(v), low=min(v), high=max(v))
                for k, v in timings.items()}
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stock", type=Path, help="Lean installation prefix")
    p.add_argument("--candidate", type=Path, help="Lean installation prefix after patch")
    p.add_argument("--pairs", type=int, default=0, help="additional timed repetitions per arm")
    p.add_argument("--work", type=Path, required=True, help="parent of temporary project")
    p.add_argument("--out", type=Path, required=True, help="new JSON output file")
    args = p.parse_args()
    require(not args.out.exists(), "Use a fresh file for --out")
    require(args.pairs >= 0 and (args.pairs == 0 or args.candidate), "Timing needs two prefixes")
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) > 2:
        os.sched_setaffinity(0, [cpus[0], cpus[2]])
    def timeout(*_):
        raise TimeoutError("Server exceeded 90 seconds")
    signal.signal(signal.SIGALRM, timeout)
    args.work.mkdir(parents=True, exist_ok=True)
    prefixes = {"stock": args.stock.resolve()}
    if args.candidate:
        prefixes["candidate"] = args.candidate.resolve()
    rows = []
    report = dict(script_sha256=sha(Path(__file__).read_bytes()), python=platform.python_version(),
                  pairs=args.pairs, fixture_sha256={k: sha(v.encode()) for k, v in FILES.items()},
                  kernel=platform.release(), affinity=sorted(os.sched_getaffinity(0)),
                  build_command=BUILD, lsp_command=SERVE, tools={}, rows=rows)
    with tempfile.TemporaryDirectory(dir=args.work.resolve()) as td:
        envs = {}
        for key, prefix in prefixes.items():
            envs[key], report["tools"][key] = setup(Path(td) / key, prefix)
        def persist():
            s = json.dumps(report, indent=2, ensure_ascii=False)
            for key, prefix in prefixes.items():
                s = s.replace(str(prefix), f"<{key}-prefix>")
            args.out.write_text(s.replace(td, "<work>") + "\n")
        serial = 0
        for n in range(args.pairs + 1):
            for case in (CASES if n == 0 else ("private", "meta-repeated")):
                serial += 1
                source = "module\n" + CASES[case][0] + f"#check {12732000 + serial}\n"
                for key in (reversed(prefixes) if n % 2 == 0 else prefixes):
                    root, env = Path(td) / key, envs[key]
                    path = root / TARGET
                    path.write_text(source)
                    row = dict(round=n, serial=serial, case=case, label=key,
                               source_sha256=sha(path.read_bytes()), load=os.getloadavg())
                    row["build"] = run(root, env, BUILD)
                    require(path.read_text() == source, "Source changed during build")
                    row["lsp"] = launch_lsp(root, env, source)
                    rows.append(row)
                    persist()
                    verify(row)
                    print(n, key, case, "ok", flush=True)
        report["summary_ms"] = summarize(rows)
        report["validated"] = True
        persist()
        print(json.dumps(report["summary_ms"], indent=2))


if __name__ == "__main__":
    main()
