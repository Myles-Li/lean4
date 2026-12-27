#!/usr/bin/env python3
"""A visible, non-inherited child trace shares its key with a hidden, inherited one."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import tempfile

from controls import consumer, lean, lsp, run, timeout


FIXTURES = {
    "Child": lean("""
        module
        public import Lean
        meta initialize Lean.registerTraceClass `key12732.inner (inherited := true)
    """),
    "PrivateEdge": lean("""
        module
        import Controls.Child
    """),
    "PublicKey": lean("""
        module
        public import Lean
        meta initialize Lean.registerTraceClass `key12732
        meta initialize Lean.registerTraceClass `key12732.inner (inherited := false)
    """),
}
BODY = """
    set_option trace.key12732 true
    run_cmd do
      let child ← Lean.isTracingEnabledFor `key12732.inner
      Lean.logInfo m!"child enabled={child}"
      if child then
        throwError "shadowed registration changed trace inheritance"
    set_option trace.key12732.inner true in
    run_cmd do
      unless ← Lean.isTracingEnabledFor `key12732.inner do
        throwError "direct child setting failed"
      Lean.logInfo "direct child enabled"
"""
FILES = {
    "JustVisible": consumer("PublicKey", BODY),
    "PrivateFirst": consumer("PrivateEdge PublicKey", BODY),
    "VisibleFirst": consumer("PublicKey PrivateEdge", BODY),
    "BothVisible": consumer("PublicKey +PrivateEdge", BODY),
}


def replay(root, native, output):
    cfg = 'name = "controls12732"\n[[lean_lib]]\nname = "Controls"\n'
    if native:
        cfg += "precompileModules = true\n"
    (root / "lakefile.toml").write_text(cfg)
    lib = root / "Controls"
    lib.mkdir()
    for name, code in (FIXTURES | FILES).items():
        (lib / (name + ".lean")).write_text(code)
    doc = dict(lean=run(["lean", "--version"], root), lake=run(["lake", "--version"], root),
               config=cfg, providers=FIXTURES, cases={})
    if worker := os.environ.get("LEAN_WORKER_PATH"):
        doc["worker_override_sha256"] = run(["sha256sum", worker], root)["stdout"].split()[0]
    for script in ("controls.py", "same_key.py"):
        doc[script] = hashlib.sha256(Path(__file__).with_name(script).read_bytes()).hexdigest()
    for name, source in FILES.items():
        build = run(["lake", "build", "Controls." + name], root)
        result = lsp(root, lib / (name + ".lean"))
        doc["cases"][name] = dict(source=source, build=build, lsp=result)
        raw = json.dumps(doc, ensure_ascii=False, indent=2).replace(str(root), "<pkg>")
        raw = raw.replace(str(Path(shutil.which("lean")).resolve().parent.parent), "<toolchain>")
        output.write_text(raw + "\n")
        print(name, build["exit"], [(d["severity"], d["message"])
                                     for d in result["diagnostics"]], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", action="store_true")
    opts = parser.parse_args()
    os.environ["LEAN_NUM_THREADS"] = "2"
    signal.signal(signal.SIGALRM, timeout)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with tempfile.TemporaryDirectory(prefix="trace-key-") as tmp:
        replay(Path(tmp).resolve(), opts.native, opts.output)
