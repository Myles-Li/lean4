#!/usr/bin/env python3
"""Replay the pinned Lean files in isolated directories, including expected failures."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.request
from extensions import coeff_cases, short_bodies
from vive import adapt_api, vive_clients, warning_clients
from direct import direct_clients

HERE = Path(__file__).resolve().parent
ORIGINALS = [s for f in ("sources.json", "controls.json", "extra.json")
             for s in json.loads((HERE / f).read_text(encoding="utf-8"))]


def obtain(s, cache, fetch):
    path = cache / s["commit"] / s["path"]
    if path.is_file():
        data = path.read_bytes()
    elif fetch:
        url = "https://raw.githubusercontent.com/{repo}/{commit}/{path}".format(**s)
        with urllib.request.urlopen(url, timeout=45) as res:
            data = res.read()
    else:
        raise FileNotFoundError(f"Pass --fetch or provide {path}")
    blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if blob != s["git_blob"]:
        raise ValueError(f"Git blob mismatch for {s['path']}, got {blob}")
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
    return data


def shorten(lines):
    s = lines.copy()
    s[189:193] = ["  simpa using h.take (i := i)\n", "", "", ""]
    s[196:200] = ["  simpa using h.drop (i := i)\n", "", "", ""]
    s[217] = s[217].replace("List.take_of_length_le, ", "")
    return s


def port(lines):
    """Keep the algorithm and every example statement. Avoid native evaluation axioms."""
    s = lines.copy()
    s[227] = "  simp [strangeSortArray]\n"
    s[305] = ""
    s[122] = s[122].replace("max_eq_if", "max_eq_ite")
    s[10] = "private def permuteSorted (sorted : Array Int) :=\n" + "".join(s[6:8]) + """
private theorem sortedWitness (xs ys : List Int) (h : xs.Perm ys) (h' : ys.Pairwise (· ≤ ·)) :
    xs.mergeSort (· ≤ ·) = ys := by
  apply List.Perm.eq_of_pairwise (le := (· ≤ ·))
  · grind
  · simpa using List.pairwise_mergeSort (α := Int) (le := (· ≤ ·)) (by grind) (by grind) xs
  · exact h'
  · exact (List.mergeSort_perm _ _).trans h

"""
    for i in range(11, 20):
        xs = s[i].partition("#")[2].partition(" = ")[0]
        # Python only proposes the witness. Lean checks permutation and ordering.
        ys = sorted(ast.literal_eval(xs))
        s[i] = s[i].rstrip().removesuffix(" native_decide") + f"""
  change permuteSorted ((#{xs} : Array Int).mergeSort) = _
  rw [Array.mergeSort_eq_toArray_mergeSort_toList,
    sortedWitness {xs} {ys} (by decide +kernel) (by decide +kernel)]
  cbv
"""
    checks = ["List.Pairwise.toList_arrayTake", "List.Pairwise.toList_arrayDrop",
              "Array.count_drop_one", "strangeSortArray_of_two_le_size"]
    return ("".join(s) + "\n" + "".join(f"#print axioms {name}\n" for name in checks)).encode()


def adaptations(inputs):
    he = inputs["HumanEval70.lean"].decode().splitlines(keepends=True)
    yield "HumanEval70Port.lean", port(he)
    yield "HumanEval70Short.lean", port(shorten(he))
    for tag, s in [("Old", he), ("Short", shorten(he))]:
        for name, excerpt, decl in [
                ("Take", s[187:193], "List.Pairwise.toList_arrayTake"),
                ("Drop", s[194:200], "List.Pairwise.toList_arrayDrop"),
                ("Count", s[209:218], "Array.count_drop_one")]:
            yield tag + name + ".lean", ("".join(excerpt) + "#print axioms " + decl + "\n").encode()
    # A targeted explicit rewrite should work across both simp sets, even under strict warnings.
    yield "StableCount.lean", ("".join(he[209:216]) + """  rw [← count_toList, ← count_toList, drop_eq_extract, toList_extract,
    size_eq_length_toList, ← List.drop_eq_extract, List.drop_one, List.count_tail, head?_toList]
#print axioms Array.count_drop_one
""").encode()
    if "LJ0077.lean" not in inputs:
        return
    lj = inputs["LJ0077.lean"].decode().splitlines(keepends=True)
    # Preserve both statements and replace the two helper proofs for an isolated name test.
    helper = (lj[9] + "  simp only [Array.take_eq_extract, Array.toList_extract, "
              "List.extract_eq_take_drop, Nat.sub_zero, List.drop_zero]\n" +
              lj[12] + "  simp only [Array.drop_eq_extract, Array.toList_extract, "
              "List.extract_eq_take_drop]\n  exact List.take_of_length_le (by simp)\n")
    yield "NameCheck.lean", helper.replace("lemma ", "theorem ").encode()
    yield "SplitPort.lean", ("".join(lj[1:7] + lj[16:29]) +
                             "  simp\n#print axioms splitArray_spec_satisfied\n").encode()


def run(args):
    lean = str(args.lean.resolve(strict=True))
    version = subprocess.check_output([lean, "--version"], text=True).strip()
    env = os.environ.copy()
    for key in ("LEAN_PATH", "LEAN_SYSROOT", "LEAN_WORKER_PATH"):
        env.pop(key, None)
    results = {"lean": version, "files": []}
    groups = {"all": {s["role"] for s in ORIGINALS}, "dev": {"development", "port", "control"},
              "holdout": {"holdout_dep", "holdout"}, "count": {"development"},
              "isolated": {"development", "port"}, "optin": {"development", "port", "original"},
              "extra": {"development", "port", "original"},
              "vive-port": {"holdout_dep", "holdout"},
              "vive-strict": {"holdout_dep", "holdout"},
              "vive-warning": {"holdout_dep", "holdout"},
              "direct": {"holdout_dep", "holdout", "development", "port", "original"}}
    sources = [s for s in ORIGINALS if s["role"] in groups[args.group]]
    inputs = {Path(s["path"]).name: obtain(s, args.cache, args.fetch) for s in sources}
    if len(inputs) != len(sources):
        raise ValueError("Conflicting basenames")
    if args.download_only:
        return
    args.cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.cache.resolve()) as temp:
        root = Path(temp)
        env["LEAN_PATH"] = os.pathsep.join([str(root)] + [str(p.resolve(strict=True)) for p in args.overlay])
        def check(name, role, data, *, strict=False):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            flags = ["-j1"]
            if strict:
                flags.append("-DwarningAsError=true")
            if name.startswith(("Coeff", "LeviCivita/")):
                flags += ["-DautoImplicit=true", "-DrelaxedAutoImplicit=false"]
            if role.startswith("holdout") or role == "module":
                flags += ["-o", str(Path(name).with_suffix(".olean"))]
            proc = subprocess.run([lean, *flags, name], env=env, cwd=root, timeout=120,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            log = proc.stdout.decode().replace(str(root), "<work>")
            item = dict(file=name, role=role, sha256=hashlib.sha256(data).hexdigest(),
                        args=flags, exit=proc.returncode, output=log,
                        warnings=log.count(": warning:"), errors=len(re.findall(r": error(?:\([^)]+\))?:", log)))
            print(f"{name}: exit {proc.returncode}, {item['errors']} errors, {item['warnings']} warnings",
                  flush=True)
            results["files"].append(item)
            if proc.returncode not in (0, 1):
                raise RuntimeError(log)
        if args.group == "direct":
            aid = args.direct.read_bytes()
            if hashlib.sha256(aid).hexdigest() != "777794e11ae3041bfdad0f74a9a26249f6be25bab5759655aac5a672d52fb836":
                raise ValueError("Expected the pinned DirectSlices.lean file")
            check("DirectSlices.lean", "module", aid, strict=True)
            if results["files"][-1]["exit"]:
                raise RuntimeError(results["files"][-1]["output"])
        if args.group in ("optin", "vive-strict"):
            aid = args.aid.read_bytes()
            if hashlib.sha256(aid).hexdigest() not in {
                    "95f805b6a33827c15ce38d4bbb3194503a803f618a94cc431a91a187250c32fc",
                    "fc86fd89cc3a049720a39765e4bd01ea24e9a0abec2d3bff85f92b6c75e5c1d4"}:
                raise ValueError("Expected a pinned ArraySlice.lean file")
            check("ArraySlice.lean", "module", aid, strict=True)
            if results["files"][-1]["exit"]:
                raise RuntimeError(results["files"][-1]["output"])
        for s in sources:
            if args.group == "direct" and not s["role"].startswith("holdout"):
                continue
            if s["role"] == "port" or args.group in ("isolated", "optin"):
                continue
            if args.group == "extra" and s["role"] != "original":
                continue
            path = s["path"].removeprefix("core/")
            if not s["role"].startswith("holdout") and s["role"] != "original":
                path = Path(path).name
            data = inputs[Path(s["path"]).name]
            if args.group in ("vive-port", "vive-strict", "vive-warning", "direct") and path.endswith("/Operations.lean"):
                check(path, "holdout_port", adapt_api(data))
            elif args.group == "vive-warning" and s["role"] == "holdout":
                if path.endswith(("/Cursor.lean", "/Rotation.lean")):
                    check(path, "holdout_strict", data, strict=True)
            elif args.group in ("vive-strict", "direct") and s["role"] == "holdout":
                continue
            else:
                check(path, s["role"], data)
        if args.group == "vive-strict":
            for name, data in vive_clients(inputs):
                check(name, "strict", data, strict=True)
        if args.group == "vive-warning":
            for name, data in warning_clients(inputs):
                check(name, "strict", data, strict=True)
        if args.group == "direct":
            for name, data in direct_clients(inputs, port=port, shorten=shorten, adaptations=adaptations):
                check(name, "strict", data, strict=True)
        if args.group in ("all", "dev", "count", "isolated"):
            for name, data in adaptations(inputs):
                if args.group == "isolated" and name.startswith("HumanEval"):
                    continue
                if args.group == "count" and not name.endswith("Count.lean"):
                    continue
                check(name, "adaptation", data)
                if name.endswith("Count.lean"):
                    check(name, "strict", data, strict=True)
        if args.group in ("all", "optin", "extra"):
            use_aid = args.group == "optin"
            for name, data in short_bodies(inputs, aid=use_aid, port=port, shorten=shorten, adaptations=adaptations):
                check(name, "strict", data, strict=True)
            for name, data in coeff_cases(inputs, aid=use_aid):
                check(name, "strict", data, strict=True)
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lean", type=Path, required=True, help="path to the Lean executable")
    p.add_argument("--overlay", type=Path, action="append", default=[], help="optional .olean root")
    p.add_argument("--cache", type=Path, required=True, help="temporary build and source cache")
    p.add_argument("--output", type=Path, help="fresh JSON result file")
    p.add_argument("--group", choices=("dev", "holdout", "count", "isolated", "all", "optin", "extra",
                                       "vive-port", "vive-strict", "vive-warning", "direct"), default="all")
    p.add_argument("--direct", type=Path, default=HERE.parents[1] / "compat" / "DirectSlices.lean",
                   help="pinned DirectSlices.lean file for --group direct")
    p.add_argument("--aid", type=Path, default=HERE.parent / "fix" / "staged" / "ArraySlice.lean",
                   help="pinned ArraySlice.lean file for --group optin")
    p.add_argument("--fetch", action="store_true", help="retrieve missing pinned inputs from GitHub")
    p.add_argument("--download-only", action="store_true")
    a = p.parse_args()
    if not a.download_only and (not a.output or a.output.exists()):
        p.error("use --output with a new path")
    result = run(a)
    if result:
        with a.output.open("x", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
            f.write("\n")
