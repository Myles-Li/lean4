"""Normalize one local Linux run. See Reproduce.md for the scratch directory layout."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def collect(work, profile, out, patch):
    def clean(f):
        s = f.read_text().replace(str(work), "<work>")
        s = re.sub(r"\x1b\[[0-9;]*m", "", s)
        return s.replace("\r", "")
    out.mkdir()
    stock = profile == "base"
    src = work/"run/main"
    prefix = work/"base" if stock else src/"build/release/stage1"
    sources = re.findall(r"^\+\+\+ b/src/(.*)$", patch.read_text(), re.M)
    binaries = ["bin/lean", "bin/lake", "lib/lean/libleanshared.so", "lib/lean/libLake_shared.so"]
    result = dict(profile=profile, patch=None if stock else sha(patch),
                  compiler={p:sha(prefix/p) for p in binaries},
                  source={"src/"+p:sha(prefix/"src/lean"/p) for p in sorted(sources)})
    for group, n in [("ct",191), ("x",6)]:
        folder = work / (group+profile)
        version = clean(folder/"version.log")
        for key in ("bin/lean", "lib/lean/libleanshared.so"):
            if result["compiler"][key]+"  "+key not in version:
                raise ValueError(key)
        if result["source"]["src/Lean/Compiler/InitAttr.lean"] not in version:
            raise ValueError("source digest")
        (out/(group+"-version.log")).write_text(version)
        (out/(group+".log")).write_text(clean(folder/"ctest.log"))
        suite = ET.parse(folder/"results.xml").getroot()
        tests = [dict(name=t.get("name"), seconds=float(t.get("time")), status=t.get("status"))
                 for t in suite.findall("testcase")]
        if len({t["name"] for t in tests}) != n or len(tests) != n or any(
                int(suite.get(k)) for k in ("failures","skipped","disabled")):
            raise ValueError(group)
        result[group] = tests
    for tag,name in (("", "stage1"), ("r", "option-phase"), ("m","projection")):
        (out/(name+".log")).write_text(clean(work/(tag+profile+".log")))
    receipt = (out/"stage1.log").read_text()
    if "Built target stage1" not in receipt or "Lean (version" not in receipt:
        raise ValueError("incomplete build")
    for module in ("Meta", "Evaluate", "Hidden", "Direct"):
        file = module+".lean.out.produced"
        got = work/("r"+profile)/"case"/file
        expected = got.with_suffix(".expected")
        raw = json.loads(got.read_bytes())
        equal = got.read_bytes() == expected.read_bytes()
        if equal != (not stock or module in ("Meta", "Evaluate")):
            raise ValueError(module)
        if not equal and raw["diagnostics"] != []:
            raise ValueError(raw)
        (out/(module+".json")).write_bytes(got.read_bytes())
    (out/"receipt.json").write_text(json.dumps(result,indent=2)+"\n")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("profile", choices=["base","patched"])
    p.add_argument("out", type=Path)
    a = p.parse_args()
    collect(a.work.resolve(), a.profile, a.out, Path(__file__).resolve().parents[1]/"fix/lean-12732.patch")
