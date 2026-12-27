"""Replay native Lake setups in separate Lean processes, varying only plugins."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile

from build import command, digest, environment, expected_errors, run, verify


MODULES = ("Baz", "PrivateBadValue", "PrivateCheck", "Meta")


def setup_hash(data):
    fixed = {k: v for k, v in data.items() if k != "plugins"}
    return sha256(json.dumps(fixed, sort_keys=True).encode()).hexdigest()


def snapshot(root):
    return {p.relative_to(root).as_posix(): digest(p) for p in root.rglob("*")
            if p.is_file() and p.name != "probe.setup.json"}


def experiment(args, work):
    args.modes, args.modules = ("native",), MODULES
    report = run(work, args)
    verify(report, args.modes, args.modules)
    root = work / "native"
    before = snapshot(root)
    env = environment(work, args)
    env.update(LEAN_PATH=str(root / ".lake/build/lib/lean"))
    probe = root / "probe.setup.json"
    results = report["interventions"] = []
    for row in report["results"]:
        module = row["module"]
        setup = json.loads((root / f".lake/build/ir/{module}.setup.json").read_bytes())
        plugins = row["setup"]["plugins"]
        if len(plugins) != 3 or "Lake_shared" not in plugins[0] or "Foo." not in plugins[1] or "Bar." not in plugins[2]:
            raise ValueError(f"Inspect plugin order before replay: {plugins}")
        for size in (3, 2, 1, 0):
            trial = {**setup, "plugins": setup["plugins"][:size]}
            probe.write_text(json.dumps(trial))
            fixed = setup_hash(json.loads(probe.read_bytes()))
            if fixed != setup_hash(setup):
                raise ValueError("Non-plugin setup fields changed")
            r = command(root, ["lean", "--setup", probe.name, "--json", f"{module}.lean"],
                        env, check=False)
            r.update(module=module, plugins=plugins[:size], fixed_setup_sha256=fixed)
            results.append(r)
            print(module, size, r["exit"], r["output"].strip(), flush=True)
    report["inputs_and_build_products_unchanged"] = before == snapshot(root)
    return report


def check(report):
    verify(report, ("native",), MODULES)
    if not report["inputs_and_build_products_unchanged"]:
        raise ValueError("Sources or Lake build products changed during replay")
    if [(r["module"], len(r["plugins"])) for r in report["interventions"]] != [
        (mod, size) for mod in MODULES for size in (3, 2, 1, 0)
    ]:
        raise ValueError("Missing or duplicate plugin intervention")
    setup = {r["module"]: r["setup"] for r in report["results"]}
    fixed_hashes = {}
    for r in report["interventions"]:
        name = r["module"]
        if r["plugins"] != setup[name]["plugins"][:len(r["plugins"])]:
            raise ValueError("Unexpected plugin list")
        if fixed_hashes.setdefault(name, r["fixed_setup_sha256"]) != r["fixed_setup_sha256"]:
            raise ValueError("A setup field other than plugins changed")
        errors = []
        for msg in map(json.loads, r["output"].splitlines()):
            if msg["severity"] == "error":
                if msg["fileName"] != f"{name}.lean" or msg.get("isSilent"):
                    raise ValueError("Unexpected diagnostic target")
                errors.append(dict(line=msg["pos"]["line"], column=msg["pos"]["column"],
                                   message=msg["data"].splitlines()[0]))
        expected = expected_errors("native" if len(r["plugins"]) >= 2 else "ir", r["module"])
        if r["exit"] != len(expected) or errors != expected:
            raise ValueError((r, expected))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use a new output path")
    with tempfile.TemporaryDirectory(prefix="plugins12732-") as work:
        report = experiment(args, Path(work).resolve())
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")
    check(report)
    print(f"Validated {len(report['interventions'])} plugin interventions.")


if __name__ == "__main__":
    main()
