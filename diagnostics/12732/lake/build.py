"""Run real Lake builds in disposable packages and preserve their diagnostics."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import tempfile
import time

from cases import CASES, DEPENDENCIES, MODES, package_config, write_project


def digest(path):
    h = sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(2**20), b""):
            h.update(chunk)
    return h.hexdigest()


def command(cwd, argv, env, check=True):
    t = time.monotonic()
    p = subprocess.run(argv, cwd=cwd, env=env, text=True, encoding="utf-8",
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    elapsed = round(time.monotonic() - t, 4)
    if check and p.returncode:
        raise RuntimeError(f"{argv} exited {p.returncode}\n{p.stdout}")
    output = p.stdout.replace(str(cwd), "<project>").replace(env["LEAN_SYSROOT"], "<prefix>")
    return dict(command=argv, exit=p.returncode, seconds=elapsed, output=output)


def diagnostic_lines(name, output):
    # Lake prefixes positional errors by severity and may display a relative path.
    regex = rf"^error: (?:.*[/\\])?{re.escape(name)}\.lean:(\d+):(\d+): (.*)$"
    return [dict(line=int(line), column=int(col), message=msg)
            for line, col, msg in re.findall(regex, output, re.M)]


def expected_errors(mode, name):
    """Observed Lake contract for the selected versions and this package layout."""
    line, col = 4, 0
    if name in ("PrivateCheck", "MetaCheck"):
        col, message = 7, "Unknown identifier `foo`"
    elif name == "Missing":
        message = "Unknown option `noSuchOption12732`"
    elif name == "Absent" or (mode == "ir" and name in {
        "Baz", "PrivateLocal", "PrivateBadValue", "Repeat", "HiddenDiamond", "PrivateMetaEdge",
    }):
        line = 5 if name in ("Repeat", "HiddenDiamond") else 4
        message = "Unknown option `foo`"
    elif name in ("DirectBadValue", "MetaBadValue", "PrivateBadValue"):
        message = "set_option value type mismatch: The value"
    else:
        return []
    return [dict(line=line, column=col, message=message)]


def verify(report, modes, modules):
    failures = []
    if len(set(modes)) != len(modes) or len(set(modules)) != len(modules):
        raise ValueError("Duplicate mode or module")
    if report["dependencies"] != {
        m: sha256(src.encode()).hexdigest() for m, src in DEPENDENCIES.items()
    }:
        raise ValueError("Wrong dependency sources")
    if report["configs"] != {m: sha256(package_config(m).encode()).hexdigest() for m in modes}:
        raise ValueError("Wrong Lake configuration")
    for mode in modes:
        prep = report["prepare"][mode]
        if prep["exit"] != 0 or prep["command"] != ["lake", "build", *DEPENDENCIES]:
            raise ValueError("Unexpected dependency build")
    if [(r["mode"], r["module"]) for r in report["results"]] != [
        (m, n) for m in modes for n in modules
    ]:
        raise ValueError("Report is missing, reordering or duplicating requested rows")
    for row in report["results"]:
        mode, name = row["mode"], row["module"]
        if row["command"] != ["lake", "build", name]:
            failures.append((mode, name, "incorrect target command"))
        expected = expected_errors(mode, name)
        if row["exit"] != len(expected) or row["errors"] != expected:
            failures.append((mode, name, "expected", expected, "observed", row["errors"]))
        if row["sha256"] != sha256(CASES[name].encode()).hexdigest():
            failures.append((mode, name, "wrong module source"))
        if row["errors"] != diagnostic_lines(name, row["output"]):
            failures.append((mode, name, "diagnostics disagree with output"))
        raw_errors = [s for s in row["output"].splitlines() if s.startswith("error: ")
                      and s not in ("error: Lean exited with code 1", "error: build failed")]
        if len(raw_errors) != len(expected):
            failures.append((mode, name, "unexpected additional diagnostic"))
        if not expected and f"Built {name} (" not in row["output"]:
            failures.append((mode, name, "missing fresh build receipt"))
        if name == "Builtin" and "Builtin.lean:5:0: 5" not in row["output"]:
            failures.append((mode, name, "missing evaluation result"))
        if name in ("DirectCheck", "PublicCheck") and "foo : Lean.Option Bool" not in row["output"]:
            failures.append((mode, name, "missing registered option declaration"))
        if name.endswith("Local") and "Nat : Type" not in row["output"]:
            failures.append((mode, name, "missing body of local set_option"))
        if expected and "type mismatch" in expected[0]["message"]:
            if "7\nhas type\n  Nat\nbut the option `foo` expects a value of type\n  Bool" not in row["output"]:
                failures.append((mode, name, "missing type detail"))
        if name == "Baz" and (row["setup"]["imports"] != ["Bar"] or row["setup"]["foo_files"]):
            failures.append((mode, name, "unexpected Baz import setup"))
        if (mode == "ir" or name == "Absent") and row["setup"]["plugins"]:
            failures.append((mode, name, "unexpected plugin"))
        if mode == "native" and name != "Absent":
            if not any("Foo." in p for p in row["setup"]["plugins"]):
                failures.append((mode, name, "missing Foo plugin"))
    if failures:
        raise ValueError(failures)


def fixture_setup(directory, module):
    path = directory / ".lake" / "build" / "ir" / f"{module}.setup.json"
    data = json.loads(path.read_bytes())
    # Record only package-relevant keys and basenames. No machine-local paths.
    arts = data.get("importArts", {})
    return dict(
        imports=sorted(set(arts) & DEPENDENCIES.keys()),
        foo_files=re.findall(r"Foo\.(?:olean|ir)[.\w]*", json.dumps(arts.get("Foo", []))),
        plugins=[Path(s if isinstance(s, str) else s["path"]).name
                 for s in data.get("plugins", [])],
        dynlibs=[Path(s).name for s in data.get("dynlibs", [])],
    )


def environment(directory, args):
    prefix = args.bin.absolute().parent
    env = os.environ.copy()
    for key in ("LEAN_PATH", "LEAN_SRC_PATH", "LEAN", "LAKE", "LEAN_GITHASH",
                "ELAN_TOOLCHAIN", "LAKE_HOME", "LAKE_OVERRIDE_LEAN", "LEAN_WORKER_PATH",
                "LAKE_ARTIFACT_CACHE", "LAKE_RESTORE_ARTIFACTS", "LAKE_PKG_URL_MAP",
                "LEAN_CC", "LEAN_AR", "CC", "AR", "LD_PRELOAD", "LD_LIBRARY_PATH",
                "CPATH", "C_INCLUDE_PATH", "LIBRARY_PATH", "COMPILER_PATH",
                "GCC_EXEC_PREFIX", "LD_AUDIT", "LD_RUN_PATH"):
        env.pop(key, None)
    env.update(PATH=str(args.bin.absolute()) + os.pathsep + os.defpath,
               LEAN_SYSROOT=str(prefix), LEAN_NUM_THREADS="2", NO_COLOR="1",
               LAKE_CACHE_DIR=str(directory / "cache"), TMPDIR=str(directory))
    return env


def run(directory, args):
    env = environment(directory, args)
    prefix = args.bin.absolute().parent
    files = ["bin/lean", "bin/lake", "lib/lean/libleanshared.so", "lib/lean/libLake_shared.so"]
    if not all((prefix / f).is_file() for f in files[:2]):
        raise ValueError("--bin must point to the directory containing lean and lake")
    report = dict(
        platform=f"{platform.system()} {platform.machine()}",
        toolchain={f: digest(prefix / f) for f in files if (prefix / f).is_file()},
        lean=command(directory, ["lean", "--version"], env)["output"].strip(),
        lake=command(directory, ["lake", "--version"], env)["output"].strip(),
        dependencies={},
        configs={}, prepare={}, results=[],
    )
    print(report["lean"], report["lake"], sep="\n", flush=True)
    for mode in args.modes:
        root = directory / mode
        write_project(root, mode)
        report["configs"][mode] = digest(root / "lakefile.toml")
        deps = {m: digest(root / f"{m}.lean") for m in DEPENDENCIES}
        if report["dependencies"] and deps != report["dependencies"]:
            raise ValueError("Dependency sources changed between modes")
        report["dependencies"] = deps
        report["prepare"][mode] = command(root, ["lake", "build", *DEPENDENCIES], env)
        for module in args.modules:
            row = command(root, ["lake", "build", module], env, check=False)
            row.update(mode=mode, module=module, sha256=digest(root / f"{module}.lean"),
                       errors=diagnostic_lines(module, row["output"]))
            try:
                row["setup"] = fixture_setup(root, module)
            except (FileNotFoundError, TypeError, ValueError):
                print(row["output"])
                raise
            report["results"].append(row)
            print(mode, module, row["exit"], row["errors"], flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", required=True, type=Path, help="toolchain bin directory")
    parser.add_argument("--out", required=True, type=Path, help="new report file")
    parser.add_argument("--modes", choices=MODES, nargs="+", default=MODES)
    parser.add_argument("--modules", choices=CASES, nargs="+", default=list(CASES))
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use a new output path")
    with tempfile.TemporaryDirectory(prefix="lake12732-") as work:
        report = run(Path(work).resolve(), args)
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")
    verify(report, args.modes, args.modules)
    print(f"Validated {len(report['results'])} Lake build outcomes.")


if __name__ == "__main__":
    main()
