"""Read the two historical Linux runs without importing either replay driver."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "rc": (
        "4.29.0-rc2", "83e54b65b65d1d3ce31d99d820a7bd5f3e219295",
        "ec630255ff70c2c41fdfdb6ec674fb5ec3a8d08f57a96827730f9f36112c682d",
        "e7e23ab794e0496fd3e3e1eabde8bb984b3f807578f398a13db5e26dfb9c3879",
    ),
    "feb": (
        "4.30.0-nightly-2026-02-25", "87ec768a509c45987a7d73258da0cc1ef047925c",
        "da0931c23f57eb66512fded91e469e3221fc71c92cf93719c2d18d9f88f95e58",
        "c149d0ba4848cb3add38f7d93614dd8699d0bdfe6effb4a25ff3e8a0207b033c",
    ),
}
DEPS = {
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
TARGETS = {
    "Baz": "module\nimport Bar\n\nset_option foo true\n",
    "Meta": "module\nmeta import Bar\n\nset_option foo true\n",
    "Direct": "module\nimport Foo\n\nset_option foo true\n",
    "PrivateCheck": "module\nimport Bar\n\n#check foo\n",
    "MetaCheck": "module\nmeta import Bar\n\n#check foo\n",
    "Builtin": "module\nimport Bar\n\nset_option pp.universes true\n#eval 3 + 2\n",
}
ALL_TARGETS = """Baz Meta Direct ViaPublic PrivateCheck MetaCheck DirectCheck PublicCheck
PrivateBadValue MetaBadValue DirectBadValue Missing Builtin PrivateLocal MetaLocal DirectLocal
HiddenDiamond PublicLast PublicFirst Repeat RepeatMeta DirectFirst DirectLast PrivateMetaEdge
PublicMetaEdge Absent Legacy""".split()
CONFIG = ('name = "repro12732"\nprecompileModules = false\n\n[[lean_lib]]\nname = "Fixture"\n'
          + 'roots = ' + json.dumps(list(DEPS) + ALL_TARGETS) + '\n')
UNKNOWN = "Unknown identifier `foo`"
UNSET = "Unknown option `foo`"


def require(value, why):
    if not value:
        raise ValueError(why)


def sha(source):
    return sha256(source.encode()).hexdigest()


def audit(version, lake, server):
    tag, commit, leanlib, lakelib = PINS[version]
    expected_hashes = {
        "bin/lean": "3e0d0d3d801675359f2d4cf9815bfdb417b20b92fdd9d48b3b14c95bbae28bbf",
        "bin/lake": "a608ff084d7e2af228b92a29d7c2fd083ba0580e46889175ec74a81678c98359",
        "lib/lean/libleanshared.so": leanlib, "lib/lean/libLake_shared.so": lakelib,
    }
    for report in (lake, server):
        require(report["platform"] == "Linux x86_64", "platform")
        require(commit in report["lean"] and tag in report["lean"] and tag in report["lake"],
                "wrong historical version")
        require(report["toolchain"] == expected_hashes, "wrong historical binary hashes")
        require(report["configs"] == {"ir": sha(CONFIG)}, "wrong package")
        require(report["dependencies"] == {n: sha(v) for n, v in DEPS.items()}, "wrong inputs")
        prep = report["prepare"]["ir"]
        require(prep["command"] == ["lake", "build", *DEPS] and prep["exit"] == 0 and
                all(f"Built {n} (" in prep["output"] for n in DEPS), "dependencies")
        require([r["module"] for r in report["results"]] == list(TARGETS), "target list")
        for row in report["results"]:
            n = row["module"]
            require(row["mode"] == "ir" and row["sha256"] == sha(TARGETS[n]), n)
    require(server["launcher"] == ["lake", "serve"] and not server["edits"], "launcher")
    require(all(lake[k] == server[k] for k in ("lean", "lake")), "different toolchains")
    sessions = server["sessions"]
    pids = [r["watchdog"] for r in sessions]
    worker_ids = [r["worker"]["pid"] for r in server["results"]]
    require(pids == [r["watchdog"] for r in server["results"]] and
            len(set(pids + worker_ids)) == 2 * len(TARGETS), "worker reuse")
    require(all(r["exit"] == 0 and not r["stderr"] for r in sessions), "launcher failure")
    comparisons = {}
    for b, s in zip(lake["results"], server["results"]):
        n = b["module"]
        msg = UNKNOWN if n.endswith("Check") else UNSET if n == "Baz" else None
        infos = [(3, 5, 0, "5")] if n == "Builtin" else []
        wanted = infos + ([(1, 4, 7 if msg == UNKNOWN else 0, msg)] if msg else [])
        require(b["command"] == ["lake", "build", n] and b["exit"] == int(bool(msg)), n)
        require(not b["setup"]["plugins"] and not b["setup"]["dynlibs"], "native build")
        require(b["setup"]["imports"] == ["Foo" if n == "Direct" else "Bar"], "setup")
        parsed = []
        for level, name, line, col, text in re.findall(
                r"^(info|error|warning): (.*\.lean):(\d+):(\d+): (.*)$", b["output"], re.M):
            require(name == f"{n}.lean", "wrong target")
            parsed.append(({"info": 3, "error": 1, "warning": 2}[level], int(line), int(col), text))
        require(parsed == wanted, "compiler output")
        require((f"Building {n} (" if msg else f"Built {n} (") in b["output"], "no build")
        require(("Lean exited with code 1" if msg else "Build completed successfully") in
                b["output"], "unsuccessful invocation")
        require(s["worker"]["verified_files"] == ["bin/lean", "lib/lean/libleanshared.so"]
                and not s["worker"]["project_libraries"], "worker identity")
        doc = {"uri": f"file:///PROJECT/ir/{n}.lean", "version": 1}
        require(s["version"] == 1 and s["waitForDiagnostics"] == {"params": doc, "result": {}}
                and s["fileProgress"] == {"textDocument": doc, "processing": []}, "incomplete")
        pub = s["publishDiagnostics"]
        require(all(pub[k] == v for k, v in doc.items()) and not pub.get("isIncremental")
                and s["publication_sizes"][-1] == len(pub["diagnostics"]), "final publication")
        observed = []
        for d in pub["diagnostics"]:
            start, end = d["range"]["start"], d["range"]["end"]
            require(start["line"] == end["line"] and d["source"] == "Lean 4", "diagnostic")
            anchor = TARGETS[n].splitlines()[start["line"]][start["character"]:end["character"]]
            require(anchor == ("#eval" if n == "Builtin" else "foo"), "wrong range")
            observed.append((d["severity"], start["line"] + 1, start["character"], d["message"]))
        require(observed == ([] if n == "Baz" else wanted), "server output")
        for r, raw in ((b, parsed), (s, observed)):
            require(r["errors"] == [{"line": l, "column": c, "message": t}
                                    for level, l, c, t in raw if level == 1], "summary mismatch")
        comparisons[n] = (b["exit"], sum(d[0] == 1 for d in observed))
    return comparisons


def main():
    rec = {}
    for key in PINS:
        rec[key] = [json.loads((ROOT / area / f"{key}.json").read_bytes())
                    for area in ("lake", "server")]
        print(key, audit(key, *rec[key]))
    mutations = {}
    mutations["same version twice"] = rec["feb"]
    for label in ["wrong shared libraries", "cached target", "wrong location",
                  "worker reused", "missing sentinel", "changed summary"]:
        b, s = deepcopy(rec["rc"])
        if label == "wrong shared libraries":
            b["toolchain"] = s["toolchain"] = rec["feb"][0]["toolchain"]
        if label == "cached target":
            b["results"][1]["output"] = "Build completed successfully"
        if label == "wrong location":
            s["results"][3]["publishDiagnostics"]["diagnostics"][0]["range"]["end"]["character"] = 9
        if label == "worker reused":
            s["results"][1]["worker"]["pid"] = s["results"][0]["worker"]["pid"]
        if label == "missing sentinel":
            s["results"][-1]["publishDiagnostics"]["diagnostics"] = []
            s["results"][-1]["publication_sizes"][-1] = 0
        if label == "changed summary":
            b["results"][0]["errors"] = []
        mutations[label] = (b, s)
    for label, pair in mutations.items():
        try:
            audit("rc", *pair)
        except ValueError:
            continue
        raise ValueError(f"Missed mutation {label}")
    print("Rejected", len(mutations), "altered reports")


if __name__ == "__main__":
    main()
