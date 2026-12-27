"""Inventory literal non-builtin option names in a Lean source checkout."""

import argparse
from pathlib import Path
import re


NAME = r"([A-Za-z_]\w*(?:\.\w+)*)"
REGISTER = re.compile(r"(?m)^[ \t]*(?:(?:public|private|protected|meta) +)*"
                      r"register_option\s+" + NAME + r"\s*:")
SET = re.compile(r"\bset_option\s+(?:_root_\.)?" + NAME)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    source = p.parse_args().source
    regs, others, uses = [], [], []
    for tree in ("src", "tests"):
        files = sorted(f for f in (source / tree).rglob("*.lean")
                       if not f.is_symlink() and f.is_file())
        if not files:
            p.error(f"Missing input {source / tree}")
        print(tree, len(files), "regular .lean files")
        for f in files:
            data = f.read_bytes().decode("utf8", "replace")
            path = f.relative_to(source).as_posix()
            parsed = set()
            for m in REGISTER.finditer(data):
                parsed.add(data.index("register_option", m.start()))
                regs.append((m[1], path, data.count("\n", 0, m.start()) + 1))
            for m in re.finditer(r"\bregister_option\b", data):
                if m.start() not in parsed:
                    others.append((path, data.count("\n", 0, m.start()) + 1))
            for m in SET.finditer(data):
                prefix = data[data.rfind("\n", 0, m.start()) + 1:m.start()]
                uses.append((m[1], path, data.count("\n", 0, m.start()) + 1, not prefix.strip()))
    keys = {x[0] for x in regs}
    print(len(regs), "registration lines,", len(keys), "spellings,",
          len({x[1] for x in regs}), "files")
    for name, path, line in regs:
        print(f"registration {path}:{line} {name}")
    for path, line in others:
        print(f"other registration token {path}:{line}")
    matches = [u for u in uses if u[0] in keys]
    commands = [u for u in matches if u[3]]
    print(len(matches), "exact name matches,", len(commands), "at line start,",
          len({u[0] for u in commands}), "keys,", len({u[1] for u in commands}), "files")
    for name, path, line, start in matches:
        print("line start" if start else "inside line", f"{path}:{line} {name}")


if __name__ == "__main__":
    main()
