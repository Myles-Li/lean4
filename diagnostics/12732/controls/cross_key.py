#!/usr/bin/env python3
"""Cross-check the same four trace keys with an ordinary option as the visible child."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import tempfile

import same_key
from controls import lean, timeout


FIXTURES = same_key.FIXTURES | {
    "PublicKey": lean("""
        module
        public import Lean
        meta initialize Lean.registerTraceClass `key12732
        public meta register_option trace.key12732.inner : Bool := { defValue := false }
    """),
}


def replay(root, native, output):
    # Reuse the exact driver and consumers from the trace-vs-trace run. Replace
    # only the provider, with no changes to same_key.py or its recorded digest.
    original = same_key.FIXTURES
    try:
        same_key.FIXTURES = FIXTURES
        same_key.replay(root, native, output)
    finally:
        same_key.FIXTURES = original
    data = json.loads(output.read_text())
    data["cross_key.py"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    os.environ["LEAN_NUM_THREADS"] = "2"
    signal.signal(signal.SIGALRM, timeout)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with tempfile.TemporaryDirectory(prefix="cross-key-") as tmp:
        replay(Path(tmp).resolve(), args.native, args.output)
