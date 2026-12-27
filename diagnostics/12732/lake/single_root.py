"""Change just a shared library's name. Compare build and fresh editor behavior."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile

from build import command, digest, diagnostic_lines, environment, expected_errors, fixture_setup
from cases import CASES, DEPENDENCIES

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from lsp import Client


MODULES = ("Baz", "PrivateBadValue", "PrivateCheck", "Meta")
LIBRARIES = {"plugin": "repro12732_Foo", "dynlib": "repro12732_Alternate"}
CONFIG = """name = "repro12732"

[[lean_lib]]
name = "Provider"
roots = ["Foo"]
precompileLibrary = true
libName = "{library}"

[[lean_lib]]
name = "Consumer"
roots = ["Bar", "Baz", "PrivateBadValue", "PrivateCheck", "Meta"]
"""


def run(args, work):
    env = environment(work, args)
    os.environ.clear()
    os.environ.update(env)
    prefix = args.bin.resolve().parent
    report = dict(
        lean=command(work, ["lean", "--version"], env)["output"].strip(),
        toolchain={f: digest(prefix / f) for f in (
            "bin/lean", "bin/lake", "lib/lean/libleanshared.so", "lib/lean/libLake_shared.so")},
        profiles={},
    )
    for kind, lib in LIBRARIES.items():
        root = work / kind
        root.mkdir()
        config = CONFIG.format(library=lib)
        (root / "lakefile.toml").write_text(config)
        for name in ("Foo", "Bar", *MODULES):
            src = (DEPENDENCIES if name in DEPENDENCIES else CASES)[name]
            (root / f"{name}.lean").write_bytes(src.encode())
        setup = command(root, ["lake", "build", "Bar"], env)
        binary = root / ".lake/build/lib" / f"lib{lib}.so"
        symbols = command(root, ["nm", "-D", "--defined-only", str(binary)], env)["output"]
        profile = report["profiles"][kind] = dict(
            config=config, sources={p.name: digest(p) for p in sorted(root.glob("*.lean"))},
            prepare=setup, library=binary.name, sha256=digest(binary),
            initializers=sorted(s.split()[-1] for s in symbols.splitlines() if "initialize_" in s),
            rows=[],
        )
        for name in MODULES:
            lake = command(root, ["lake", "build", name], env, check=False)
            lake["setup"] = fixture_setup(root, name)
            with Client(root, via_lake=True) as client:
                path = Path(f"{name}.lean")
                client.edit(path, (root / path).read_text(), 1)
            entry = dict(module=name, lake=lake, editor=client.last, exit=client.proc.returncode,
                         stderr=client.stderr)
            profile["rows"].append(entry)
            print(kind, name, lake["exit"], client.last["publication_sizes"], flush=True)
    data = json.dumps(report, indent=2, ensure_ascii=False)
    return data.replace(work.as_uri(), "file:///PROJECT").replace(
        str(work), "<project>").replace(str(prefix), "<prefix>")


def verify(d, profile):
    profiles = d["profiles"]
    def require(ok, *detail):
        if not ok:
            raise ValueError(detail)
    required_sources = {name + ".lean": sha256(({**DEPENDENCIES, **CASES})[name].encode()).hexdigest()
                        for name in ("Bar", "Foo", *MODULES)}
    require(profiles["plugin"]["sha256"] == profiles["dynlib"]["sha256"], "different provider bytes")
    pids, watchdogs = set(), set()
    differences = []
    for kind, lib in LIBRARIES.items():
        group = profiles[kind]
        require(group["config"] == CONFIG.format(library=lib), kind, "config")
        require(group["sources"] == required_sources, kind, "sources")
        require(group["prepare"]["exit"] == 0, kind, "dependency build")
        require(group["library"] == f"lib{lib}.so", kind, "library name")
        require("initialize_repro12732_Foo" in group["initializers"], kind, "initializer")
        require([r["module"] for r in group["rows"]] == list(MODULES), kind, "coverage")
        for row in group["rows"]:
            name, lake, edit = row["module"], row["lake"], row["editor"]
            key = (kind, name)
            setup = lake["setup"]
            require(setup["plugins"] == ["libLake_shared.so"] +
                    ([group["library"]] if kind == "plugin" else []), key, setup)
            require(setup["dynlibs"] == ([group["library"]] if kind == "dynlib" else []), key, setup)
            require(setup["imports"] == (["Bar", "Foo"] if name == "Meta" else ["Bar"]), key, setup)
            require(lake["command"] == ["lake", "build", name], key, "target")
            mode = "native" if kind == "plugin" else "ir"
            expected = expected_errors(mode, name)
            require(lake["exit"] == len(expected) and diagnostic_lines(name, lake["output"]) == expected,
                    key, "Lake", lake["output"])
            doc = dict(uri=f"file:///PROJECT/{kind}/{name}.lean", version=1)
            pub = edit["publishDiagnostics"]
            require(row["exit"] == 0 and "falling back" not in row["stderr"].lower(), key, "exit")
            require(edit["fileProgress"] == dict(textDocument=doc, processing=[]), key, "progress")
            require(edit["waitForDiagnostics"] == dict(params=doc, result={}), key, "wait")
            require(all(pub[k] == v for k, v in doc.items()), key, "document")
            require(edit["publication_sizes"][-1] == len(pub["diagnostics"]), key, "publication size")
            worker = edit["worker"]
            require(worker["verified_files"] == ["bin/lean", "lib/lean/libleanshared.so"], key, "worker")
            require(any(Path(p).name == group["library"] for p in worker["project_libraries"]),
                    key, "missing library")
            pids.add(worker["pid"])
            watchdogs.add(edit["watchdog"])
            errors = [dict(line=m["range"]["start"]["line"] + 1,
                           column=m["range"]["start"]["character"],
                           message=m["message"].splitlines()[0])
                      for m in pub["diagnostics"] if m["severity"] == 1]
            require(errors == expected_errors("native" if profile == "base" else mode, name),
                    key, "editor", errors)
            if errors != expected:
                differences.append(key)
    require(len(pids) == len(watchdogs) == 8, "reused server")
    print("Identical provider binaries", profiles["plugin"]["sha256"] == profiles["dynlib"]["sha256"])
    print("Editor vs build error differences in 8 pairs", differences)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", type=Path, help="omit to check the existing output")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--profile", choices=("base", "patched"), required=True)
    args = parser.parse_args()
    if args.bin is not None:
        if args.out.exists():
            parser.error("Use a new output path")
        with tempfile.TemporaryDirectory(prefix="singleroot12732-") as work:
            result = run(args, Path(work).resolve())
        with args.out.open("x", encoding="utf-8") as f:
            f.write(result + "\n")
    verify(json.loads(args.out.read_bytes()), args.profile)
