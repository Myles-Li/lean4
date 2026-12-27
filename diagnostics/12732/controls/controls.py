#!/usr/bin/env python3
"""Adversarial controls for Lean #12732. Linux, Python 3.10+, no third-party packages."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import tempfile
import textwrap


def lean(source):
    return textwrap.dedent(source).strip() + "\n"


PROVIDERS = {
    "Provider": lean("""
        module
        public import Lean
        namespace First
        public meta register_option pair12732 : Bool := { defValue := false }
        public register_option run12732 : Bool := { defValue := false }
        public meta initialize alt12732 : Lean.Option Nat ←
          Lean.Option.register `other12732 { defValue := 0 }
        meta initialize Lean.registerTraceClass `controls12732
        meta initialize Lean.registerTraceClass `parent12732.child (inherited := true)
        meta initialize
          Lean.registerOption `manual12732 {
            name := `manual12732, declName := `absent12732, defValue := .ofString ""
          }
        public initialize stored12732 : Nat ← do
          let d ← Lean.getOptionDecl `run12732
          if d.name != `run12732 then
            throw (IO.userError "runtime option missing during initialization")
          pure 12732
        end First
    """),
    "Bridge": lean("""
        module
        import Controls.Provider
        public def fromBridge : Nat := First.stored12732
        public def lateLookup : IO Nat := do
          let d ← Lean.getOptionDecl `run12732
          pure (if d.name == `run12732 then 12733 else 0)
    """),
    "Parent": lean("""
        module
        public import Lean
        meta initialize Lean.registerTraceClass `parent12732
    """),
    "Second": lean("""
        module
        public import Lean
        namespace Second
        public meta register_option pair12732 : Nat := { defValue := 11 }
        end Second
    """),
}


def consumer(imports, body, modular=True):
    head = ("module\n" if modular else "") + "".join(
        ("meta " if name.startswith("+") else "") + "import Controls." + name.lstrip("+") + "\n"
        for name in imports.split())
    return head + "import Lean\n" + lean(body) + "#eval 19003\n"


SCOPE = """
    set_option pair12732 true
    set_option pair12732 false in
    run_cmd do
      unless (← Lean.getOptions).get? (α := Bool) `pair12732 == some false do
        throwError "wrong scoped value"
      Lean.logInfo "scoped=false"
    run_cmd do
      unless (← Lean.getOptions).get? (α := Bool) `pair12732 == some true do
        throwError "option leaked out of scope"
      Lean.logInfo "restored=true"
    set_option other12732 771
    set_option manual12732 "manual"
    set_option trace.controls12732 true
    run_cmd do
      unless (← Lean.getOptions).get? (α := Nat) `other12732 == some 771 do
        throwError "alias missing"
      unless (← Lean.getOptions).get? (α := String) `manual12732 == some "manual" do
        throwError "manual option missing"
      unless ← Lean.isTracingEnabledFor `controls12732 do
        throwError "trace class missing"
      Lean.logInfo "alias and manual OK"
"""
COLLISION = """
    set_option pair12732 23
    run_cmd do
      unless (← Lean.getOptions).get? (α := Nat) `pair12732 == some 23 do
        throwError "wrong registration"
      Lean.logInfo "second=23"
"""
TRACE = """
    set_option trace.parent12732 true
    run_cmd do
      let registered := (← Lean.getOptionDecls).contains `trace.parent12732.child
      let enabled ← Lean.isTracingEnabledFor `parent12732.child
      Lean.logInfo m!"child registered={registered}, enabled={enabled}"
      if registered != enabled then
        throwError "inherited trace class outlived its registration"
"""
CASES = {
    "Scope": consumer("Provider", SCOPE),
    "MetaScope": consumer("+Bridge", SCOPE),
    "LegacyScope": consumer("Bridge", SCOPE, modular=False),
    "Mixed": consumer("Provider", """
        set_option pair12732 true
        set_option run12732 true
    """),
    "MixedMeta": consumer("+Provider", """
        set_option pair12732 true
        set_option run12732 true
    """),
    "Hidden": consumer("Bridge", """
        set_option pair12732 true
        set_option run12732 true
        set_option other12732 771
        set_option manual12732 "manual"
        set_option trace.controls12732 true
    """),
    "Guard": consumer("Bridge", """
        /-- error: Unknown option `pair12732` -/
        #guard_msgs in
        set_option pair12732 true
    """),
    "Eval": consumer("Bridge", "#eval fromBridge"),
    "EvalMeta": consumer("+Bridge", "#eval fromBridge"),
    "Late": consumer("Bridge", "#eval lateLookup"),
    "LateMeta": consumer("+Bridge", "#eval lateLookup"),
    "Trace": consumer("Parent Bridge", TRACE),
    "TraceMeta": consumer("Parent +Bridge", TRACE),
    "SecondOnly": consumer("Second", COLLISION),
    "Collision": consumer("Bridge Second", COLLISION),
    "Reverse": consumer("Second Bridge", COLLISION),
    "Both": consumer("Provider Second", COLLISION),
}


def run(cmd, cwd):
    proc = subprocess.run(cmd, capture_output=True, cwd=cwd, text=True, timeout=120)
    return dict(command=cmd, exit=proc.returncode, stdout=proc.stdout, stderr=proc.stderr)


def libraries(pid, root):
    """List project libraries mapped into Linux file worker processes below lake serve."""
    seen, queue, found = set(), [pid], []
    while queue:
        child = queue.pop()
        if child in seen:
            continue
        seen.add(child)
        proc = Path("/proc", str(child))
        try:
            for file in (proc / "task").glob("*/children"):
                queue.extend(map(int, file.read_text().split()))
            if b"--worker" in (proc / "cmdline").read_bytes().split(b"\0"):
                found.append(sorted({line.split()[-1] for line in (proc / "maps").read_text().splitlines()
                                     if str(root) + "/" in line and line.endswith(".so")}))
        except FileNotFoundError:
            continue
    return found


def lsp(root, path):
    """Open exactly once in a fresh server. Require a reply and a publication for this version."""
    uri = path.as_uri()
    publishes = []
    notices = []
    progress = []
    with tempfile.TemporaryFile(dir=root) as log:
        proc = subprocess.Popen(["lake", "serve"], cwd=root, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=log, start_new_session=True)

        def send(**body):
            content = json.dumps(dict(jsonrpc="2.0", **body)).encode()
            proc.stdin.write(f"Content-Length: {len(content)}\r\n\r\n".encode() + content)
            proc.stdin.flush()

        def wait(request):
            while True:
                size = None
                while True:
                    line = proc.stdout.readline()
                    if not line:
                        raise RuntimeError("unexpected EOF")
                    if line in [b"\r\n", b"\n"]:
                        break
                    if line.lower().startswith(b"content-length:"):
                        size = int(line.split(b":")[1])
                if size is None:
                    raise RuntimeError("missing Content-Length")
                msg = json.loads(proc.stdout.read(size))
                method = msg.get("method")
                params = msg.get("params", {})
                if method == "textDocument/publishDiagnostics":
                    if params.get("uri") == uri and params.get("version") == 1:
                        if params.get("isIncremental"):
                            raise RuntimeError("unexpected incremental publication")
                        publishes.append(params["diagnostics"])
                elif method == "$/lean/fileProgress":
                    if params.get("textDocument") == dict(uri=uri, version=1):
                        progress.append(params["processing"])
                elif method == "window/showMessage":
                    notices.append(params)
                if "id" in msg and method:
                    send(id=msg["id"], result=None)
                elif msg.get("id") == request:
                    if "error" in msg:
                        raise RuntimeError(str(msg["error"]))
                    return msg["result"]

        status = {}
        signal.alarm(60)
        try:
            send(id=1, method="initialize", params=dict(processId=os.getpid(),
                 rootUri=root.as_uri(), capabilities=dict(textDocument=dict(
                     publishDiagnostics=dict(versionSupport=True)))))
            wait(1)
            send(method="initialized", params={})
            send(method="textDocument/didOpen", params=dict(textDocument=dict(
                languageId="lean4", uri=uri, version=1, text=path.read_text())))
            send(id=2, method="textDocument/waitForDiagnostics", params=dict(uri=uri, version=1))
            status["wait"] = wait(2)
            if not publishes:
                raise RuntimeError("no diagnostics publication for requested URI and version")
            status.update(progress=progress[-1] if progress else None,
                          publications=len(publishes), diagnostics=publishes[-1],
                          worker_libraries=libraries(proc.pid, root))
            send(method="textDocument/didClose", params=dict(textDocument=dict(uri=uri)))
            send(id=3, method="shutdown", params=None)
            wait(3)
            send(method="exit", params=None)
            proc.wait(timeout=8)
        except (TimeoutError, RuntimeError, BrokenPipeError, subprocess.TimeoutExpired) as exc:
            status["protocol_error"] = str(exc)
        finally:
            signal.alarm(0)
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait(timeout=3)
        log.seek(0)
        return dict(command=["lake", "serve"], exit=proc.returncode, uri=uri, version=1,
                    notices=notices, stderr=log.read().decode(errors="replace"), **status)


def timeout(*_):
    raise TimeoutError("server timeout")


def replay(root, args):
    cfg = 'name = "controls12732"\n[[lean_lib]]\nname = "Controls"\n'
    if args.native:
        cfg += "precompileModules = true\n"
    (root / "lakefile.toml").write_text(cfg)
    lib = root / "Controls"
    lib.mkdir()
    for name, body in (PROVIDERS | CASES).items():
        (lib / (name + ".lean")).write_text(body)
    doc = dict(lean=run(["lean", "--version"], root), lake=run(["lake", "--version"], root),
               script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               config=cfg, providers=PROVIDERS, cases={})

    def save():
        raw = json.dumps(doc, indent=2, ensure_ascii=False).replace(str(root), "<pkg>")
        raw = raw.replace(str(Path(shutil.which("lean")).resolve().parent.parent), "<toolchain>")
        args.output.write_text(raw + "\n")

    doc["prep"] = run(["lake", "build", "Controls.Bridge", "Controls.Second"], root)
    save()
    if doc["prep"]["exit"]:
        raise RuntimeError(doc["prep"])
    for name in args.cases or CASES:
        path = lib / (name + ".lean")
        batch = run(["lake", "build", "Controls." + name], root)
        entry = dict(source=path.read_text(), build=batch)
        setup = root / ".lake" / "build" / "ir" / "Controls" / (name + ".setup.json")
        if setup.is_file():
            data = json.loads(setup.read_text())
            entry["dynlibs"] = data.get("dynlibs", [])
            entry["plugins"] = data.get("plugins", [])
        doc["cases"][name] = entry
        save()
        if not args.batch_only:
            entry["lsp"] = lsp(root, path)
        save()
        info = entry.get("lsp", {})
        print(name, batch["exit"], info.get("protocol_error", ""),
              [(m["severity"], m["message"][:100]) for m in info.get("diagnostics", [])], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--cases", nargs="+", choices=list(CASES))
    parser.add_argument("--batch-only", action="store_true")
    args = parser.parse_args()
    signal.signal(signal.SIGALRM, timeout)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.environ["LEAN_NUM_THREADS"] = "2"
    with tempfile.TemporaryDirectory(prefix="controls12732-") as tmp:
        replay(Path(tmp).resolve(), args)


if __name__ == "__main__":
    main()
