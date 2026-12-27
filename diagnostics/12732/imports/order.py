"""Vary the first visit to a module while retaining its final data and phase."""

import argparse
import json
import os
from pathlib import Path
import re
import tempfile

from probe import lsp, run


SOURCES = {
    "Witness": """module
public import Lean
public meta register_option order12732 : Bool := { defValue := false }
""",
    "Bridge": "module\nimport Witness\n",
    "Watcher": """module
public import Lean
meta import Lean
public meta initialize observation12732 : Lean.Option Bool ← do
  let key := if (← Lean.getOptionDecls).contains `order12732 then `early12732 else `late12732
  Lean.Option.register key { defValue := false }
""",
}
ORDERS = {
    "HiddenFirst": ["Bridge", "Watcher", "Witness"],
    "LateOnly": ["Bridge", "Watcher", "Witness"],
    "EarlyOnly": ["Bridge", "Watcher", "Witness"],
    "WatcherFirst": ["Watcher", "Bridge", "Witness"],
    "WitnessFirst": ["Witness", "Bridge", "Watcher"],
    "WithoutBridge": ["Watcher", "Witness"],
}
PROBE = """import Lean

open Lean in
run_cmd do
  let mods := (← getEnv).header.modules
  let some m := mods.find? (·.module == `Witness) | throwError "Witness absent"
  let order := mods.filterMap fun i =>
    if [`Bridge, `Watcher, `Witness].contains i.module then some i.module.toString else none
  let seq := String.intercalate "/" order.toList
  logInfo m!"SEQUENCE {seq} data={m.hasData} runtime={m.irPhases == .runtime}"

set_option order12732 true
set_option late12732 true
set_option early12732 true
#check Nat
"""


def config_text():
    return ('name = "firstVisit"\n[[lean_lib]]\nname = "Cases"\n'
            f'roots = {json.dumps(list(SOURCES) + list(ORDERS))}\n')


def consumer(name, legacy):
    body = "module\n" + "".join(f"import {m}\n" for m in ORDERS[name]) + PROBE
    if legacy:
        body = body.replace("data={m.hasData}", "constant={(← getEnv).contains `order12732}")
    if name == "LateOnly":
        body = body.replace("set_option early12732 true\n", "")
    if name == "EarlyOnly":
        body = body.replace("set_option late12732 true\n", "")
    return body


def read(messages):
    orders = [m for m in messages if m.startswith("SEQUENCE ")]
    if len(orders) != 1 or "Nat : Type" not in messages:
        raise ValueError(messages)
    return orders[0]


def check(rows, repaired, legacy=False):
    expected = {
        "HiddenFirst": ("Bridge/Watcher/Witness", "Witness/Bridge/Watcher"),
        "LateOnly": ("Bridge/Watcher/Witness", "Witness/Bridge/Watcher"),
        "EarlyOnly": ("Bridge/Watcher/Witness", "Witness/Bridge/Watcher"),
        "WatcherFirst": ("Watcher/Bridge/Witness", "Watcher/Witness/Bridge"),
        "WitnessFirst": ("Witness/Bridge/Watcher", "Witness/Bridge/Watcher"),
        "WithoutBridge": ("Watcher/Witness", "Watcher/Witness"),
    }
    if len(rows) != len(expected) or {r["name"] for r in rows} != set(expected):
        raise ValueError("Incomplete order cases")
    for r in rows:
        name = r["name"]
        if r["source"] != consumer(name, legacy):
            raise ValueError(f"Unexpected source for {name}")
        keys = ["order12732"]
        if name != "EarlyOnly":
            keys.append("late12732")
        if name != "LateOnly":
            keys.append("early12732")
        if re.findall(r"^set_option (\w+) true$", r["source"], re.M) != keys:
            raise ValueError(f"Unexpected settings for {name}")
        for i, side in enumerate(["lake", "server"]):
            sequence = expected[name][i]
            hidden = name in ("HiddenFirst", "LateOnly", "EarlyOnly")
            seen = name == "WitnessFirst" or (hidden and i == 1 and not repaired)
            missing = "late12732" if seen else "early12732"
            errors = [f"Unknown option `{missing}`"] if missing in keys else []
            flag = "constant" if legacy else "data"
            trace = f"SEQUENCE {sequence} {flag}=true runtime=true"
            if i == 0:
                messages = [(3 if kind == "info" else 1, msg) for kind, msg in r["lake_diagnostics"]]
            else:
                messages = [(d["severity"], d["message"]) for d in r["lsp_diagnostics"]]
                for d in r["lsp_diagnostics"]:
                    target = "run_cmd do" if d["message"] == trace else (
                        "#check Nat" if d["message"] == "Nat : Type" else f"set_option {missing} true")
                    if d["range"]["start"]["line"] != r["source"].splitlines().index(target):
                        raise ValueError((name, d, target))
            wanted = [(3, trace), (3, "Nat : Type")] + [(1, msg) for msg in errors]
            if (sorted(messages) != sorted(wanted) or r[side]["trace"] != trace
                    or r[side]["errors"] != errors or (i == 0 and r["exit"] != int(bool(errors)))):
                raise ValueError((name, side, r[side]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--repaired", action="store_true",
                        help="Expect batch initializer order also on the server")
    parser.add_argument("--legacy", action="store_true",
                        help="Measure constant availability on versions without EffectiveImport.hasData")
    parser.add_argument("--verify-only", action="store_true",
                        help="Read an existing result without running Lean")
    args = parser.parse_args()
    if args.verify_only:
        record = json.loads(args.output.read_text())
        if record["sources"] != SOURCES or record["config"] != config_text():
            raise ValueError("The dependency fixtures or configuration changed")
        check(record["results"], args.repaired, args.legacy)
        print("Verified six pairs for", record["lean"])
        return
    os.environ["LEAN_NUM_THREADS"] = "2"
    with tempfile.TemporaryDirectory(prefix="first-visit-") as tmp:
        root = Path(tmp).resolve()
        config = config_text()
        (root / "lakefile.toml").write_text(config)
        for name, source in SOURCES.items():
            (root / f"{name}.lean").write_text(source)
        rows = []
        for name in ORDERS:
            body = consumer(name, args.legacy)
            (root / f"{name}.lean").write_text(body)
            result = run(root, "lake", "build", name)
            matches = re.findall(rf"(error|info): {name}\.lean:\d+:\d+: (.*)", result.stdout)
            if result.returncode not in (0, 1) or not matches:
                raise RuntimeError(result.stdout)
            diagnostics = lsp(root, name)
            batch = {"trace": read([m for _, m in matches]),
                     "errors": [m for kind, m in matches if kind == "error"]}
            server = {"trace": read([d["message"] for d in diagnostics]),
                      "errors": [d["message"] for d in diagnostics if d["severity"] == 1]}
            print(name, batch, server, flush=True)
            rows.append({"name": name, "source": body, "lake": batch, "server": server,
                         "exit": result.returncode, "lake_diagnostics": matches,
                         "lsp_diagnostics": diagnostics})
        record = {"lean": run(root, "lean", "--version").stdout.strip(),
                  "sources": SOURCES, "config": config, "results": rows}
        args.output.write_text(json.dumps(record, indent=2) + "\n")
        check(rows, args.repaired, args.legacy)


if __name__ == "__main__":
    main()
