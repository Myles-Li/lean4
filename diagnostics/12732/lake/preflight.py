"""Check Linux toolchain provenance and compile a native fixture in a new package."""
import argparse
import json
from pathlib import Path
import re
import shlex
import tempfile

from build import command, digest, environment, fixture_setup
from cases import write_project


def preflight(args, root):
    write_project(root, "native")
    prefix = args.bin.resolve().parent
    env = environment(root, args)
    for cmd in (["env", "-u", "LEAN_SYSROOT", "lean", "--print-prefix"],
                ["lake", "env", "lean", "--print-prefix"]):
        out = command(root, cmd, env)["output"].strip().splitlines()[-1]
        if out != "<prefix>":
            raise ValueError(("Unexpected Lean prefix", cmd, out))
    matched = {}
    for tool in ("lean", "lake"):
        libs = []
        path = prefix / "bin" / tool
        if not path.resolve().is_relative_to(prefix):
            raise ValueError(f"{tool} points outside the selected toolchain")
        data = command(root, ["ldd", str(path)], env)["output"]
        if "not found" in data:
            raise ValueError(data)
        for name, location in re.findall(r"(lib(?:lean|Lake|Init)\S+) => (.*?) \(0x", data):
            lib = Path(location.replace("<prefix>", str(prefix))).resolve()
            if lib != prefix / "lib/lean" / name:
                raise ValueError((tool, name, location))
            libs.append(name)
        if "libleanshared.so" not in libs or tool == "lake" and "libLake_shared.so" not in libs:
            raise ValueError(("Unexpected loader dependencies", tool, libs))
        matched[tool] = sorted(libs)
    native = command(root, ["lake", "-v", "build", "Baz"], env)
    setup = fixture_setup(root, "Baz")
    cc = "<prefix>/bin/clang" if (args.bin / "clang").exists() else "cc"
    trace = native["output"]
    for text in ("<prefix>/bin/lean <project>/Baz.lean", f"{cc} -c -o ", f"{cc} -shared -o ",
                 "-I <prefix>/include", "repro12732_Foo.so.rsp", "repro12732_Bar.so.rsp"):
        if text not in trace:
            raise ValueError(("Unexpected native build trace", text, trace))
    if "Foo" in setup["imports"] or not any(s.endswith("_Foo.so") for s in setup["plugins"]):
        raise ValueError(setup)
    version = command(root, [cc.replace("<prefix>", str(prefix)), "--version"], env)
    rsp, external = {}, {}
    for lib in ("repro12732_Foo.so", "repro12732_Bar.so"):
        file = root / ".lake/build/lib/lean" / lib
        if not file.is_file():
            raise ValueError(lib)
        entries = []
        for arg in shlex.split(file.with_suffix(".so.rsp").read_text()):
            arg = arg.replace(str(root), "<project>").replace(str(prefix), "<prefix>")
            if arg.startswith("/"):
                name = Path(arg).name
                if name not in ("libuv.a", "libssl.so", "libcrypto.so"):
                    raise ValueError(("Unexpected absolute dependency", arg))
                external[name] = digest(Path(arg))
                arg = "<external>/" + name
            entries.append(arg)
        if "<prefix>/lib/lean" not in entries:
            raise ValueError(("Missing Lean search path", lib, entries))
        rsp[lib] = entries
    paths = {f"lib/lean/{n}" for names in matched.values() for n in names}
    paths.update(("bin/lean", "bin/lake", "lib/lean/libcadical.a"))
    return dict(lean=command(root, ["lean", "--version"], env)["output"].strip(),
                toolchain={f: digest(prefix / f) for f in sorted(paths)},
                loader=matched, compiler=version["output"].splitlines()[0], build=native,
                setup=setup, link_arguments=rsp, external=external)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.bin = args.bin.resolve()
    if args.out.exists():
        parser.error("Use a new output path")
    with tempfile.TemporaryDirectory(prefix="check12732-") as work:
        report = preflight(args, Path(work).resolve())
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(report["lean"], report["compiler"], report["setup"], sep="\n")
