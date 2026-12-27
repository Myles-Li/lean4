"""Separate the three pre-order rules and the effect of importing list lemmas."""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import os
import re
import subprocess
import tempfile

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("lean", type=Path)
parser.add_argument("variant", choices=("matrix", "stock", "A", "B"))
parser.add_argument("scratch", type=Path)
args = parser.parse_args()
lean = args.lean.absolute()
env = dict(os.environ, LEAN_NUM_THREADS="1")
for key in ("LEAN_PATH", "LEAN_SYSROOT", "LEAN_WORKER_PATH"):
    env.pop(key, None)
version = subprocess.check_output([lean, "--version"], text=True, env=env).strip()
lib = Path(subprocess.check_output([lean, "--print-libdir"], text=True, env=env).strip())
lemmas = lib / "Init/Data/Array/Lemmas.olean"
result = dict(lean=version, variant=args.variant, lemmas_sha256=sha256(lemmas.read_bytes()).hexdigest(),
              checks={})
template = (here / "ImportBoundary.lean").read_text(encoding="utf8")
head, rest = template.split("\n\n", 1)
examples = [s for s in rest.splitlines() if s.startswith("example ")]
if len(examples) != 4:
    raise ValueError("expected four examples")

# Same imports as Init/Data/ByteArray/Basic.lean, before the adaptation.
original = """module
prelude
import all Init.Data.UInt.BasicAux
public import Init.Data.Array.DecidableEq
public import Init.Data.List.Attach
import Init.Data.Array.Bootstrap
import Init.Data.Array.Lemmas
import Init.Omega"""
# The append equation after unfolding the array part of fastAppend and copySlice.
append = """example (ys : Array α) : (xs ++ ys).toList =
    (xs.extract 0 xs.size ++ ys.extract 0 (0 + ys.size) ++
     xs.extract (xs.size + min ys.size (ys.size - 0)) xs.size).toList := by simp [-Array.append_assoc]
"""
names = ["endpoint", "past", "drop", "take", "append"]


def command(params, source=None):
    p = subprocess.run([lean, "-j1", *params], input=source, cwd=work, env=env, timeout=90,
                       text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return dict(status=p.returncode, log=p.stdout)


def probe(tag, source, expect, traced=False):
    numbered = [i for i, s in enumerate(source.splitlines(), 1) if s.startswith("example ")]
    lookup = {i: label for i, label in zip(numbered, names)}
    if len(numbered) == 5:
        lookup[numbered[-1] + 2] = "append"
    if traced:
        lookup = {numbered[0]: "past"}
    row = command(["--stdin"], source)
    log = row["log"]
    errors = re.findall(r"^<stdin>:(\d+):\d+: error: unsolved goals$", log, re.M)
    failed = sorted(lookup[int(i)] for i in errors)
    if (row["status"] != int(bool(expect)) or failed != sorted(expect)
            or len(errors) != log.count("error") or "warning" in log or "sorry" in log
            or log.count("⊢ List.drop") != len(errors)):
        raise RuntimeError((tag, source, log))
    row.update(source=sha256(source.encode()).hexdigest(), failed=failed)
    result["checks"][tag] = row
    return log


def run():
    # Bit order is nested take, direct suffix, early trim.
    local = args.variant == "matrix"
    if local:
        provider = (here / "RuleProvider.lean").read_bytes()
        (work / "RuleProvider.lean").write_bytes(provider)
        output = command(["-o", "RuleProvider.olean", "RuleProvider.lean"])
        if output["status"] or output["log"]:
            raise RuntimeError(output)
        result["provider"] = sha256(provider).hexdigest()
        env["LEAN_PATH"] = str(work)
        probe("plain", template, [])
    for mask in (range(8) if local else [7 if args.variant == "B" else 0]):
        selected = [s for s, bit in zip(("nested", "suffix", "trim"), (4, 2, 1)) if bit & mask]
        label = format(mask, "03b") if local else args.variant
        provider_import = "\nimport RuleProvider" if local else ""
        attributes = ""
        if local and selected:
            attributes = "\nattribute [local simp ↓] " + " ".join("Boundary." + s for s in selected)
        failures = (names[:3] if mask & 3 else []) + (["take"] if mask & 1 else [])
        for key, header, footer in [("small", head, ""), ("append", original, append)]:
            for add in [False, True]:
                extra = "\nimport Init.Data.List.TakeDrop" if add else ""
                h = header + provider_import + extra + attributes + "\n\n"
                required = [] if add else failures + (["append"] if footer and mask & 3 else [])
                probe(f"{label}-{key}" + ("-list" if add else ""), h + rest + footer, required)
        if mask in (0, 1, 2, 7):
            for env_name in ("minimal", "with-list", "disabled"):
                list_import = "\nimport Init.Data.List.TakeDrop" if env_name != "minimal" else ""
                disable = " [-List.drop_eq_nil_iff]" if env_name == "disabled" else ""
                h = head + provider_import + list_import + attributes + "\n\n"
                src = (h + rest.split("example ", 1)[0] + "set_option trace.Meta.Tactic.simp.rewrite true in\n"
                       + examples[1] + disable + "\n")
                expected = ["past"] if mask & 3 and env_name != "with-list" else []
                log = probe(label + "-trace-" + env_name, src, expected, True)
                if mask & 3 and env_name == "with-list" and "List.drop_eq_nil_iff:" not in log:
                    raise RuntimeError(log)


with tempfile.TemporaryDirectory(dir=args.scratch.resolve(), prefix="imports-") as tmp:
    work = Path(tmp)
    run()
print(json.dumps(result, indent=2, ensure_ascii=False))
