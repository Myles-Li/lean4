"""Cross-check saved build identities, test selections, diagnostics and proof receipts."""
from hashlib import sha256
import json
from pathlib import Path
import re

def load(p):
    return json.loads(Path(p).read_bytes())

def digest(p):
    return sha256(Path(p).read_bytes()).hexdigest()

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def inspect(profile):
    folder = Path("evidence",profile)
    r = load(folder/"receipt.json")
    require(r["profile"] == profile,profile)
    expected_patch = None if profile == "base" else digest("fix/lean-12732.patch")
    require(r["patch"] == expected_patch, "patch")
    for file in (f"lake/{profile}.json",f"server/{profile}.json",f"review/{profile}-original.json"):
        require(load(file)["toolchain"] == r["compiler"],file)
    tests = set()
    for k,n in (("ct",191),("x",6)):
        names = {row["name"] for row in r[k] if row["status"] == "run" and row["seconds"] > 0}
        require(len(r[k]) == len(names) == n and not tests.intersection(names), k)
        log = (folder/(k+".log")).read_text()
        passed = re.findall(r"Test +#\d+: (\S+) +\.+ +Passed",log)
        require(len(passed)==n and set(passed)==names and f"0 tests failed out of {n}" in log, k+" log")
        v = (folder/(k+"-version.log")).read_text()
        require(r["compiler"]["lib/lean/libleanshared.so"] in v and
                r["source"]["src/Lean/Compiler/InitAttr.lean"] in v, k+" binary")
        tests.update(names)
    require("Built target stage1" in (folder/"stage1.log").read_text(), "build did not finish")
    for m in ("Hidden","Direct","Meta","Evaluate"):
        expected = Path("upstream/tests/pkg/option_phase", m+".lean.out.expected")
        got = folder/(m+".json")
        mismatch = profile=="base" and m in ("Hidden","Direct")
        require((got.read_bytes()!=expected.read_bytes())==mismatch,m)
        if mismatch:
            e = load(expected)
            e["diagnostics"] = []
            require(e==load(got),m+" unexpected difference")
    proof = (folder/"projection.log").read_text()
    require("Lean default kernel accepts the solution" in proof and "sorry" not in proof
            and digest("model/Projection.lean") in proof and "[propext, Classical.choice, Quot.sound]" in proof,
            "model proof")
    return r,tests

if __name__=="__main__":
    a,old = inspect("base")
    b,new = inspect("patched")
    require(old==new and len(old)==197,"different CTest sets")
    require(a["source"].keys()==b["source"].keys() and len(a["source"])==12 and
            all(a["source"][k]!=b["source"][k] for k in a["source"]), "sources")
    lib = "lib/lean/libleanshared.so"
    require(a["compiler"][lib]!=b["compiler"][lib],"library")
    require(load("evidence/cli.json")["sha256"] ==
            {"base":a["compiler"][lib],"patched":b["compiler"][lib]}, "CLI libraries")
    eq = load("evidence/cli-equal.json")
    require(eq["sha256"] == load("evidence/cli.json")["sha256"] and
            set(eq["prefix_bytes"]) == {"base","patched"} and
            len(set(eq["prefix_bytes"].values())) == 1, "equal length paths")
    conditions = load("audit/stage1/conditions.json")
    for arm,r in (("stock",a),("candidate",b)):
        require(conditions["tools"][arm]==r["compiler"],"audit toolchain")
    for file in ("comparison.json","stress-comparison.json"):
        require(conditions[file]["sha256"] == digest("audit/stage1/"+file),file)
    for p in ("evidence/abi.log", "evidence/trial/abi.log"):
        abi = Path(p).read_text().splitlines()
        if p=="evidence/abi.log":
            require(abi[0] == b["compiler"][lib], "wrong ABI check library")
        else:
            require(abi[0] in Path("evidence/trial/binaries.sha256").read_text(),"trial library")
        require(len(abi)==5 and abi[1]==abi[3]=="uint8_t lean_has_mod_init_core(lean_object*);"
                and "uint8_t lean_has_mod_init_core" in abi[2] and abi[4]=="present=true absent=false",p)
    audit = load("audit/projection-final.json")
    for f in ("model/Projection.lean","audit/ProjectionAudit.lean","audit/projection.py","fix/lean-12732.patch"):
        require(audit["files"][Path(f).name] == digest(f),f)
    require([s["exit"] for s in audit["steps"]]==[0,0,0,0,0,0,1,1,0],"proof audit controls")
    print("Matched build identities, 197 CTests per build, four regression files and model records.")
