#!/usr/bin/env python3
"""Check which Lean artifacts reflect a body-only edit under the module system."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile

# Keep the import mode fixed in the last two modules to isolate @[expose].
FORMS = {
    "Target": ("import", "", "valB"),
    "Plain": ("public import", "", "plainValue"),
    "Exposed": ("public import", "@[expose] ", "exposedValue"),
}


def compare(root, lake):
    env = dict(os.environ, LEAN_NUM_THREADS="1", LAKE_CACHE_DIR="",
               LAKE_ARTIFACT_CACHE="false", NO_COLOR="1", TMPDIR=str(root))
    env["PATH"] = str(lake.parent) + os.pathsep + env["PATH"]
    for key in ("LEAN_PATH", "LEAN_SRC_PATH", "LEAN_SYSROOT", "LAKE_HOME", "LAKE", "LEAN"):
        env.pop(key, None)
    errors = []

    def check(cond, label):
        print("[ok]" if cond else "[FAIL]", label)
        if not cond:
            errors.append(label)

    def invoke(*parts):
        tool = lake if parts[0] == "lake" else lake.with_name("lean")
        print("$", *parts, flush=True)
        r = subprocess.run([tool, *parts[1:]], cwd=root, env=env, encoding="utf-8",
                           stderr=subprocess.STDOUT, stdout=subprocess.PIPE, timeout=120)
        out = r.stdout.replace(str(root), "<project>").replace(
            str(lake.parent.parent), "<toolchain>")
        print(out, end="" if out.endswith("\n") or not out else "\n")
        print(f"[exit {r.returncode}]", flush=True)
        return r.returncode, out

    def write(name, text):
        print("---", name)
        print(text, end="")
        (root / name).write_text(text, encoding="utf-8")

    def snapshot(module):
        base = root / ".lake/build"
        files = {"source": root / "B" / (module + ".lean")}
        for subtree in ("lib/lean", "ir"):
            for f in (base / subtree / "B").glob(module + ".*"):
                if f.is_file():
                    files[f.name[len(module):]] = f
        result = {name: sha256(f.read_bytes()).hexdigest() for name, f in files.items()}
        print(f"B.{module} SHA-256")
        for key, digest in sorted(result.items()):
            print(f"{key:18s} {digest}")
        return result

    print("LEAN_NUM_THREADS=1 LAKE_CACHE_DIR='' LAKE_ARTIFACT_CACHE=false")
    check(invoke("lean", "--version")[0] == 0, "Lean starts")
    check(invoke("lake", "--version")[0] == 0, "Lake starts")
    (root / "B").mkdir()
    write("lakefile.toml", 'name = "bodyedit"\n[[lean_lib]]\nname = "B"\n')
    write("B/Leaf.lean", "module\npublic def leaf : Nat := 7\n")
    history = []
    modules = ["+B." + name for name in FORMS]
    for rhs in ("1", "leaf"):
        print("\n=== Body", rhs, "===")
        for name, (mode, attr, value) in FORMS.items():
            write("B/" + name + ".lean",
                  f"module\n{mode} B.Leaf\n{attr}public def {value} : Nat := {rhs}\n")
        if history:
            for module in modules:
                rc, out = invoke("lake", "build", "--no-build", module + ":olean")
                check(rc == 3 and "out-of-date" in out, module + " is stale before rebuilding")
        rc, out = invoke("lake", "build", *modules)
        if rc:
            raise RuntimeError("Fixture build failed")
        history.append({name: snapshot(name) for name in FORMS})
        check(invoke("lake", "build", "--no-build", *modules)[0] == 0,
              "all three build checks pass after the build")
        for name in ("Plain", "Exposed"):
            value = FORMS[name][2]
            write("Probe.lean", f"module\nimport B.{name}\nexample : {value} = {rhs} := rfl\n")
            rc, out = invoke("lake", "env", "lean", "Probe.lean")
            if name == "Plain":
                check(rc == 1 and "rfl" in out and value in out,
                      "an ordinary import cannot unfold the plain definition")
            else:
                check(rc == 0, "an ordinary import can unfold the exposed definition")
        rc, out = invoke("lake", "shake", "--force", "--explain", "B.Target")
        if rhs == "1":
            check(rc == 1 and "remove #[import B.Leaf]" in out,
                  "fresh artifacts allow removing the unused import")
        else:
            check(rc == 0 and "because `valB` refers to `leaf`" in out,
                  "fresh artifacts identify the required import")

    print("\n=== Digest comparison after the body-only edit ===")
    required = {".olean", ".olean.private", ".olean.server", ".ir", ".ilean"}
    for name in FORMS:
        old, new = (snapshot_set[name] for snapshot_set in history)
        check(old.keys() == new.keys() and required <= new.keys(), name + " outputs present")
        changed = {k for k in new if new.get(k) != old.get(k)}
        print(name, "changed", *sorted(changed))
        print(name, "unchanged", *sorted(set(new) - changed))
        check((".olean" in changed) == (name == "Exposed"),
              name + " public .olean reflects only an exposed body")
        check("source" in changed and ".ir" in changed, name + " source and IR changed")
    if errors:
        raise SystemExit("Failed checks: " + ", ".join(errors))
    print("PASS: a stable public .olean alone does not establish stale compilation")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lake", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="bodyedit-", dir=Path.cwd()) as tmp:
        compare(Path(tmp).resolve(), args.lake.resolve(strict=True))
