"""Trace option registration, initializer execution and the import table on Linux.

Run with a matching lean and lake on PATH. See README.md for the supported pin.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import signal
import subprocess
import tempfile
import threading


SOURCES = {
    "Witness": """module
public import Lean
meta import Lean

meta initialize
  if let some dir ← IO.getEnv "WITNESS_12732" then
    IO.FS.writeFile (dir ++ s!"/{← IO.Process.getPID}.meta") "ran"

initialize
  if let some dir ← IO.getEnv "WITNESS_12732" then
    IO.FS.writeFile (dir ++ s!"/{← IO.Process.getPID}.runtime") "ran"

public meta register_option witnessMeta : Bool := { defValue := false }
public register_option witnessRuntime : Bool := { defValue := false }
""",
    "Bridge": "module\nimport Witness\n",
    "Relay": "module\nmeta import Bridge\n",
    "RelayStop": "module\nmeta import InnerMeta\n",
    "Reexport": "module\npublic import Witness\n",
    "InnerMeta": "module\nmeta import Witness\n",
    "OutMeta": "module\npublic meta import Witness\n",
    "Spare": "module\n",
    "Chain": """module
public import InnerMeta
public import Lean
meta import Lean
public meta register_option chainControl : Bool := { defValue := false }
""",
}

CASES = {
    "NoPath": "",
    "PrivatePath": "import Bridge",
    "MetaPath": "meta import Bridge",
    "Direct": "import Witness",
    "DirectMeta": "meta import Witness",
    "PublicPath": "import Reexport",
    "PrivateMeta": "import InnerMeta",
    "PublicMeta": "import OutMeta",
    "Mixed": "import Bridge\nmeta import Bridge",
    "MixedRev": "meta import Bridge\nimport Bridge",
    "Rescue": "import Bridge\nimport Witness",
    "RescueRev": "import Witness\nimport Bridge",
    "PublicFirst": "import Reexport\nimport Bridge",
    "PrivateFirst": "import Bridge\nimport Reexport",
    "MetaFirst": "meta import Bridge\nimport Reexport",
    "MetaLast": "import Reexport\nmeta import Bridge",
    "Repeated": "import Bridge\nimport Bridge",
    "IndirectFirst": "import InnerMeta\nimport Reexport",
    "IndirectLast": "import Reexport\nimport InnerMeta",
    "Transitive": "import Chain",
    "DeepNative": "import Relay",
    "DeepMetaStop": "import RelayStop",
    "ImportAll": "import all Bridge",
    "DirectAll": "import all Witness",
    "Legacy": "import Bridge",
}

BODY = """import Lean
import Lean.Compiler.InitAttr

open Lean in
run_cmd do
  let env ← getEnv
  let some dir ← IO.getEnv "WITNESS_12732" | throwError "missing marker directory"
  let file := dir ++ s!"/{← IO.Process.getPID}"
  let ranM ← System.FilePath.pathExists (file ++ ".meta")
  let ranR ← System.FilePath.pathExists (file ++ ".runtime")
  let mods := env.header.modules
  let data := match mods.find? (·.module == `Witness) with
    | none => "absent"
    | some m =>
      let phase := match m.irPhases with
        | .runtime => "runtime"
        | .comptime => "comptime"
        | .all => "all"
      s!"{m.hasData}/{phase}"
  let ir ← interpretedModInits.get
  let interpreted := ir.contains `Witness
  let backend := fun (name : Name) =>
    if !mods.any (·.module == name) then "-"
    else if ir.contains name then "I" else "N"
  let chain := s!"{backend `InnerMeta}/{backend `Chain}"
  let raw ← getOptionDecls
  let regM := raw.contains `witnessMeta
  let regR := raw.contains `witnessRuntime
  let constM := env.contains `witnessMeta
  let constR := env.contains `witnessRuntime
  logInfo m!"W12732 data={data} interpreted={interpreted} ran={ranM}/{ranR} registry={regM}/{regR} constants={constM}/{constR} chain={chain} control={raw.contains `chainControl}"

set_option witnessMeta true
set_option witnessRuntime true
#check Nat
"""


def run(root, *cmd):
    result = subprocess.run(cmd, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            timeout=180, text=True)
    if result.returncode and cmd[:2] != ("lake", "build"):
        raise RuntimeError(result.stdout)
    return result


def lsp(root, name):
    """Wait for all diagnostics in one fresh server. Never reuse a worker."""
    path = root / f"{name}.lean"
    uri = path.as_uri()
    pipe = subprocess.Popen(["lake", "env", "lean", "--server"], cwd=root,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, start_new_session=True)
    inbox = queue.Queue()
    final = []

    def read():
        try:
            while True:
                headers = {}
                while line := pipe.stdout.readline():
                    if not line.strip():
                        break
                    key, value = line.strip().split(b":", 1)
                    headers[key.lower()] = value
                if not line:
                    break
                inbox.put(json.loads(pipe.stdout.read(int(headers[b"content-length"]))))
        finally:
            inbox.put(None)

    def send(**msg):
        packet = json.dumps({"jsonrpc": "2.0", **msg}).encode()
        pipe.stdin.write(f"Content-Length: {len(packet)}\r\n\r\n".encode() + packet)
        pipe.stdin.flush()

    def request(n, method, params):
        send(id=n, method=method, params=params)
        while True:
            msg = inbox.get(timeout=90)
            if msg is None:
                raise RuntimeError(f"Early EOF during {name} {method}")
            if msg.get("method") == "textDocument/publishDiagnostics":
                p = msg["params"]
                if p["uri"] == uri and p.get("version") == 1:
                    if not p.get("isIncremental"):
                        final.clear()
                    final.extend(p["diagnostics"])
            if "id" in msg and "method" in msg:
                send(id=msg["id"], result=None)
            elif msg.get("id") == n:
                if "result" not in msg:
                    raise RuntimeError(msg)
                return msg["result"]

    threading.Thread(target=read, daemon=True).start()
    try:
        request(1, "initialize", {"processId": None, "rootUri": root.as_uri(), "capabilities": {}})
        send(method="initialized", params={})
        send(method="textDocument/didOpen", params={"textDocument": {
            "uri": uri, "version": 1, "languageId": "lean4", "text": path.read_text()}})
        request(2, "textDocument/waitForDiagnostics", {"uri": uri, "version": 1})
        result = final.copy()
        request(3, "shutdown", None)
        send(method="exit")
        if pipe.wait(timeout=10) != 0:
            raise RuntimeError(f"Unclean server exit {pipe.returncode}")
        return result
    finally:
        if pipe.poll() is None:
            os.killpg(pipe.pid, signal.SIGTERM)
            pipe.wait(timeout=10)


def parse(name, mode, output, errors, status):
    traces = re.findall(r"W12732 [^\r\n]+", output)
    if len(traces) != 1 or not re.search(r"Nat : Type\b", output):
        raise RuntimeError(f"{mode}/{name} missing independent sentinels\n{output}")
    if status != int(bool(errors)):
        raise RuntimeError(f"{mode}/{name} build status contradicts diagnostics\n{output}")
    fields = dict(x.split("=", 1) for x in traces[0].split()[1:])
    accepted = []
    for opt in ("witnessMeta", "witnessRuntime"):
        expected = f"Unknown option `{opt}`"
        accepted.append(str(expected not in errors).lower())
        if expected in errors:
            errors.remove(expected)
    if errors:
        raise RuntimeError(f"{mode}/{name} unexpected error(s): {errors}")
    fields["accepted"] = "/".join(accepted)
    if mode == "ir" and (fields["data"] != "absent") != (fields["interpreted"] == "true"):
        raise RuntimeError(f"{mode}/{name} unexpected interpreter state: {fields}")
    if mode != "ir" and fields["interpreted"] != "false":
        raise RuntimeError(f"{mode}/{name} unexpected interpreter fallback: {fields}")
    return fields


def sample(root, mode, name):
    source = (root / f"{name}.lean").read_text()
    cli = run(root, "lake", "build", name)
    artifact = root / ".lake/build/ir" / f"{name}.setup.json"
    if not artifact.is_file():
        raise RuntimeError(cli.stdout)
    setup = json.loads(artifact.read_text())
    plugins = [Path(p["path"] if isinstance(p, dict) else p).name for p in setup["plugins"]]
    dynlibs = [Path(p).name for p in setup["dynlibs"]]
    diagnostics = lsp(root, name)
    errors = re.findall(rf"error: .*?{name}\.lean:\d+:\d+: (.*)", cli.stdout)
    cli_fields = parse(name, mode, cli.stdout, errors.copy(), cli.returncode)
    server_errors = [d["message"] for d in diagnostics if d["severity"] == 1]
    server_fields = parse(name, mode, "\n".join(d["message"] for d in diagnostics),
                          server_errors.copy(), int(bool(server_errors)))
    print(mode, name, cli_fields["accepted"], server_fields["accepted"], flush=True)
    return {"case": name, "mode": mode, "sha256": hashlib.sha256(source.encode()).hexdigest(),
            "lake": cli_fields, "server": server_fields,
            "lake_exit": cli.returncode, "lake_errors": errors, "diagnostics": diagnostics,
            "plugins": plugins, "dynlibs": dynlibs,
            "lake_diagnostics": [s for s in cli.stdout.splitlines()
                                 if re.match(rf"(error|info|warning): {name}\.lean:", s)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    modes = ("ir", "native", "shared", "hybrid")
    parser.add_argument("--mode", choices=[*modes, "all"], default="all")
    parser.add_argument("--cases", choices=list(CASES), nargs="+", default=list(CASES))
    args = parser.parse_args()
    os.environ["LEAN_NUM_THREADS"] = "2"
    results = []
    calls = {}
    setups = {}
    for mode in (modes if args.mode == "all" else [args.mode]):
        with tempfile.TemporaryDirectory(prefix="witness-") as tmp:
            root = Path(tmp).resolve()
            os.environ["WITNESS_12732"] = str(root)
            fixtures = SOURCES.copy()
            for name in args.cases:
                prefix = "" if name == "Legacy" else "module\n"
                fixtures[name] = prefix + CASES[name] + "\n" + BODY
                if name == "Transitive":
                    fixtures[name] += "set_option chainControl true\n"
            external = list(SOURCES) if mode == "shared" else (
                ["Witness", "Spare"] if mode == "hybrid" else [])
            local = [n for n in fixtures if n not in external]
            config = ('name = "witness12732"\n'
                      f'precompileModules = {str(mode == "native").lower()}\n'
                      '[[lean_lib]]\nname = "Local"\n'
                      f'roots = {json.dumps(local)}\n')
            if external:
                config += ('[[lean_lib]]\nname = "Provider"\nprecompileLibrary = true\n'
                           f'roots = {json.dumps(external)}\n')
            (root / "lakefile.toml").write_text(config)
            setups[mode] = config
            for name, source in fixtures.items():
                (root / f"{name}.lean").write_text(source)
            version = run(root, "lean", "--version").stdout.strip()
            lake = run(root, "lake", "--version").stdout.strip()
            built = run(root, "lake", "build", *SOURCES)
            if built.returncode:
                raise RuntimeError(built.stdout)
            for name in args.cases:
                results.append(sample(root, mode, name))
            if mode != "ir":
                calls[mode] = {}
                for caller, callee in [("InnerMeta", "Witness"), ("Relay", "Bridge"),
                                       ("Bridge", "Witness"), ("RelayStop", "InnerMeta")]:
                    c_file = root / ".lake/build/ir" / f"{caller}.c"
                    lines = [s.strip() for s in c_file.read_text().splitlines()
                             if "res = runtime_initialize_" in s and callee in s]
                    if len(lines) != 1:
                        raise RuntimeError(f"Unexpected calls in {caller}.c: {lines}")
                    calls[mode][caller] = lines[0]
            evidence = {
                "lean": version, "lake": lake, "results": results,
                "native_call": calls, "configs": setups,
                "fixtures": {n: hashlib.sha256(s.encode()).hexdigest() for n, s in fixtures.items()},
            }
            args.output.write_text(json.dumps(evidence, indent=2) + "\n")


if __name__ == "__main__":
    main()
