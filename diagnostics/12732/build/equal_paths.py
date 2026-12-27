"""Repeat the CLI experiment under equal-length paths. Use same-filesystem temporary hard links."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import cli_cost

def alias(src, dst):
    (dst/"bin").mkdir(parents=True)
    os.link(src/"bin/lean",dst/"bin/lean")
    shutil.copytree(src/"lib/lean",dst/"lib/lean",copy_function=os.link,symlinks=True)
    for name in ("bin/lean","lib/lean/libleanshared.so"):
        if not (src/name).samefile(dst/name):
            raise ValueError(name)
    prefix = subprocess.check_output([dst/"bin/lean","--print-prefix"],text=True,
                                     env=dict(PATH=os.defpath)).strip()
    if Path(prefix) != dst:
        raise ValueError(prefix)

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path)
    p.add_argument("stock",type=Path)
    p.add_argument("patched",type=Path)
    p.add_argument("--work",type=Path,required=True)
    args=p.parse_args()
    if args.file.exists():
        p.error("supply a new report path")
    with tempfile.TemporaryDirectory(prefix="eq12732-",dir=args.work.resolve()) as tmp:
        root=Path(tmp)
        paths={"base":root/"A","patched":root/"B"}
        for label,prefix in zip(cli_cost.ARMS,(args.stock,args.patched)):
            alias(prefix.resolve(),paths[label])
        # The two consumer directories must have equal lengths as well.
        out=cli_cost.run(root/"project",paths,equal=True)
        out["prefix_bytes"]={k:len(os.fsencode(v)) for k,v in paths.items()}
        args.file.write_text(json.dumps(out,indent=2)+"\n")
    cli_cost.check(out)
