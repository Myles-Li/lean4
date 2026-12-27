"""Shared inputs for two independent drivers. Standard library only.

Foo, Bar and Baz follow thorimur's example in leanprover/lean4#12732.
The strings in Foo distinguish documentation from the fallback description.
"""
from pathlib import Path
import argparse
import json


MODES = ("ir", "native")
DEPENDENCIES = {
    "Foo": """module
public import Lean

/-- Documentation marker 12732. -/
public meta register_option foo : Bool := {
  defValue := true
  descr := "Description marker 12732."
}
""",
    "Bar": "module\nimport Foo\n",
    "OtherBar": "module\nimport Foo\n",
    "Pub": "module\npublic import Foo\n",
    "ViaMeta": "module\nmeta import Foo\n",
    "ViaPubMeta": "module\npublic meta import Foo\n",
}


def use(imports, command="set_option foo true"):
    return f"module\n{imports}\n\n{command}\n"


CASES = {
    "Baz": use("import Bar"),
    "Meta": use("meta import Bar"),
    "Direct": use("import Foo"),
    "ViaPublic": use("import Pub"),
    "PrivateCheck": use("import Bar", "#check foo"),
    "MetaCheck": use("meta import Bar", "#check foo"),
    "DirectCheck": use("import Foo", "#check foo"),
    "PublicCheck": use("import Pub", "#check foo"),
    "PrivateBadValue": use("import Bar", "set_option foo 7"),
    "MetaBadValue": use("meta import Bar", "set_option foo 7"),
    "DirectBadValue": use("import Foo", "set_option foo 7"),
    "Missing": use("import Foo", "set_option noSuchOption12732 true"),
    "Builtin": use("import Bar", "set_option pp.universes true\n#eval 3 + 2"),
    "PrivateLocal": use("import Bar", "set_option foo false in\n#check Nat"),
    "MetaLocal": use("meta import Bar", "set_option foo false in\n#check Nat"),
    "DirectLocal": use("import Foo", "set_option foo false in\n#check Nat"),
    "HiddenDiamond": use("import Bar\nimport OtherBar"),
    "PublicLast": use("import Bar\nimport Pub"),
    "PublicFirst": use("import Pub\nimport Bar"),
    "Repeat": use("import Bar\nimport Bar"),
    "RepeatMeta": use("import Bar\nmeta import Bar"),
    "DirectFirst": use("import Foo\nimport Bar"),
    "DirectLast": use("import Bar\nimport Foo"),
    "PrivateMetaEdge": use("import ViaMeta"),
    "PublicMetaEdge": use("import ViaPubMeta"),
    "Absent": use("import Init"),
    "Legacy": "import Bar\n\nset_option foo true\n",
}


def package_config(mode):
    if mode not in MODES:
        raise ValueError(mode)
    return (
        'name = "repro12732"\n'
        f'precompileModules = {str(mode == "native").lower()}\n'
        '\n[[lean_lib]]\nname = "Fixture"\n'
        f'roots = {json.dumps([*DEPENDENCIES, *CASES])}\n'
    )


def write_project(root: Path, mode: str):
    """Generate a fresh package. Refuse to reuse a nonempty directory."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError(f"Expected an empty directory: {root}")
    (root / "lakefile.toml").write_bytes(package_config(mode).encode())
    for module, source in {**DEPENDENCIES, **CASES}.items():
        (root / f"{module}.lean").write_bytes(source.encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--mode", choices=MODES, default=MODES[0])
    args = parser.parse_args()
    write_project(args.directory, args.mode)
