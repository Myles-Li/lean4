"""Check saved Lake and LSP traces against an independent table of expectations."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import tempfile


# The first column is the batch entry for Witness. The second is its LSP entry.
TABLE = {
    "NoPath": ("absent", "absent"),
    "PrivatePath": ("absent", "false/runtime"),
    "MetaPath": ("false/comptime", "false/comptime"),
    "Direct": ("true/runtime", "true/runtime"),
    "DirectMeta": ("true/comptime", "true/comptime"),
    "PublicPath": ("true/runtime", "true/runtime"),
    "PrivateMeta": ("absent", "false/runtime"),
    "PublicMeta": ("true/comptime", "true/comptime"),
    "Mixed": ("false/comptime", "false/all"),
    "MixedRev": ("false/comptime", "false/all"),
    "Rescue": ("true/runtime", "true/runtime"),
    "RescueRev": ("true/runtime", "true/runtime"),
    "PrivateFirst": ("true/runtime", "true/runtime"),
    "PublicFirst": ("true/runtime", "true/runtime"),
    "MetaFirst": ("true/all", "true/all"),
    "MetaLast": ("true/all", "true/all"),
    "Repeated": ("absent", "false/runtime"),
    "IndirectFirst": ("true/runtime", "true/runtime"),
    "IndirectLast": ("true/runtime", "true/runtime"),
    "Transitive": ("absent", "false/runtime"),
    "DeepNative": ("absent", "false/runtime"),
    "DeepMetaStop": ("absent", "false/runtime"),
    "ImportAll": ("true/runtime", "true/runtime"),
    "DirectAll": ("true/all", "true/all"),
    "Legacy": ("true/all", "true/all"),
}
MODES = ("ir", "native", "shared", "hybrid")
NONE, META, RUNTIME, BOTH = ("false/false", "true/false", "false/true", "true/true")
OPTIONS = ("witnessMeta", "witnessRuntime")


def require(value, *context):
    if not value:
        raise ValueError(context)


def batch(mode, name):
    if name == "NoPath":
        return NONE
    if mode == "native":
        return BOTH
    if mode == "shared":
        if name in {"PrivateMeta", "Transitive", "DeepNative"}:
            return RUNTIME
        if name in {"IndirectFirst", "IndirectLast", "ImportAll"}:
            return BOTH
    return {"absent": NONE, "true/runtime": META}.get(TABLE[name][0], BOTH)


def expect(mode, name, server, patched, raw=False):
    data = TABLE[name][server]
    child = "I" if mode in {"ir", "hybrid"} else "N"
    if name == "Transitive":
        chain = f"{child}/{child}"
    elif name in {"PrivateMeta", "IndirectFirst", "IndirectLast"} or (server and name == "DeepMetaStop"):
        chain = f"{child}/-"
    else:
        chain = "-/-"
    ran = BOTH if server and name != "NoPath" else batch(mode, name)
    accepted = batch(mode, name) if patched else ran
    return {
        "data": data,
        "interpreted": str(data != "absent" and mode == "ir").lower(),
        "ran": ran, "registry": ran if raw else accepted,
        "constants": BOTH if data.startswith("true/") else NONE,
        "chain": chain, "control": str(name == "Transitive").lower(),
        "accepted": accepted,
    }


def source_digests():
    # Import the generator solely for byte identity. No parsing or verdict logic is shared.
    import probe
    source = dict(probe.SOURCES)
    for name, imports in probe.CASES.items():
        body = ("" if name == "Legacy" else "module\n") + imports + "\n" + probe.BODY
        if name == "Transitive":
            body += "set_option chainControl true\n"
        source[name] = body
    return source, {n: hashlib.sha256(s.encode()).hexdigest() for n, s in source.items()}


def check_diagnostics(row, source, server, expected):
    name = row["case"]
    context = (row["mode"], name, "server" if server else "lake")
    trace = "W12732 " + " ".join(f"{k}={v}" for k, v in expected.items() if k != "accepted")
    lines = source.splitlines()
    required = [(3, lines.index("run_cmd do"), trace), (3, lines.index("#check Nat"), "Nat : Type")]
    for flag, opt in zip(expected["accepted"].split("/"), OPTIONS):
        if flag == "false":
            required.append((1, lines.index(f"set_option {opt} true"), f"Unknown option `{opt}`"))
    if server:
        got = [(d["severity"], d["range"]["start"]["line"], d["message"])
               for d in row["diagnostics"]]
    else:
        got = []
        for line in row["lake_diagnostics"]:
            m = re.fullmatch(rf"(info|error): {name}\.lean:(\d+):0: (.*)", line)
            require(m, context, line)
            got.append((1 if m[1] == "error" else 3, int(m[2]) - 1, m[3]))
        require(row["lake_exit"] == int(len(required) > 2), context, "exit status")
        require(sorted(row["lake_errors"]) == sorted(msg for sev, _, msg in required if sev == 1),
                context, "errors")
    require(sorted(got) == sorted(required), context, "diagnostics", got, required)


def verify(path, patched, raw=False, failed_abi=False):
    obj = json.loads(path.read_text())
    src, digests = source_digests()
    require(obj["fixtures"] == digests, path, "fixture hashes")
    require(set(obj["configs"]) == set(MODES), path, "mode inventory")
    for mode, config in obj["configs"].items():
        external = {"shared": [n for n in src if n not in TABLE],
                    "hybrid": ["Witness", "Spare"]}.get(mode, [])
        local = [n for n in src if n not in external]
        lines = ['name = "witness12732"', f"precompileModules = {str(mode == 'native').lower()}",
                 "[[lean_lib]]", 'name = "Local"', f"roots = {json.dumps(local)}"]
        if external:
            lines.extend(["[[lean_lib]]", 'name = "Provider"', "precompileLibrary = true",
                          f"roots = {json.dumps(external)}"])
        require(config == "\n".join(lines) + "\n", mode, "configuration")
        if mode != "ir":
            calls = {"Bridge": "Witness", "InnerMeta": "Witness", "Relay": "Bridge",
                     "RelayStop": "InnerMeta"}
            for caller, target in calls.items():
                call = obj["native_call"][mode][caller]
                require(re.fullmatch(rf"res = runtime_initialize_.*{target}\(builtin\);", call),
                        mode, caller, "native call site")
    rows = {(r["mode"], r["case"]): r for r in obj["results"]}
    require(len(rows) == len(obj["results"]) and set(rows) == {(m, n) for m in MODES for n in TABLE},
            path, "duplicates or incomplete matrix")
    for (mode, name), row in rows.items():
        require(row["sha256"] == digests[name], mode, name, "source changed")
        has_path = name != "NoPath"
        has_plugin = any("Witness" in f and f.endswith(".so") for f in row["plugins"])
        has_library = any("Provider" in f and f.endswith(".so") for f in row["dynlibs"])
        require(has_plugin == (mode == "native" and has_path), mode, name, "setup plugins")
        require(has_library == (mode in {"shared", "hybrid"} and has_path),
                mode, name, "setup dynlibs")
        for idx, side in enumerate(("lake", "server")):
            wanted = expect(mode, name, idx, patched, raw)
            if failed_abi and mode == "hybrid" and side == "server":
                # Describes the archived failed run only. The incorrect ABI is unpredictable.
                wanted["accepted"] = batch("shared", name)
            require(wanted == row[side], mode, name, side, wanted, row[side])
            check_diagnostics(row, src[name], idx, wanted)
    print(path.name, obj["lean"])
    for m in MODES:
        group = [r for (mode, _), r in rows.items() if mode == m]
        choices = Counter((a, b) for r in group
                          for a, b in zip(r["lake"]["accepted"].split("/"),
                                          r["server"]["accepted"].split("/")))
        file_diffs = sum(bool(r["lake_exit"]) != any(d["severity"] == 1 for d in r["diagnostics"])
                         for r in group)
        key_diffs = sum(r["lake"]["accepted"] != r["server"]["accepted"] for r in group)
        print(m, "Lake/LSP yes-yes, no-no, no-yes, yes-no",
              *(choices[key] for key in [("true", "true"), ("false", "false"),
                                         ("false", "true"), ("true", "false")]),
              "| file-status differences", file_diffs, "| files with different keys", key_diffs)
    return rows, obj["configs"]


def negative_controls(path, order_path):
    """Damage temporary copies. Each failure must be recognized by the checker."""
    import order
    for change in ("omit row", "drop diagnostic", "disable marker", "flip outcome", "change backend"):
        data = json.loads(path.read_text())
        rows = data["results"]
        if change == "omit row":
            rows.pop()
        elif change == "drop diagnostic":
            rows[0]["diagnostics"].pop()
        elif change == "disable marker":
            rows[1]["server"]["ran"] = NONE
        elif change == "flip outcome":
            rows[4]["lake"]["accepted"] = NONE
        else:
            data["configs"]["native"] = data["configs"]["ir"]
        with tempfile.TemporaryDirectory(prefix="check-") as tmp:
            damaged = Path(tmp) / "test.json"
            damaged.write_text(json.dumps(data))
            try:
                verify(damaged, False)
            except ValueError:
                print("Rejected altered input", change)
            else:
                raise ValueError(f"Unexpected acceptance for {change}")
    order_rows = json.loads(order_path.read_text())["results"]
    order.check(order_rows, False)
    order_rows[0]["source"] = order_rows[0]["source"].replace("import Witness", "import Watcher")
    try:
        order.check(order_rows, False)
    except ValueError:
        print("Rejected altered input", "change import")
    else:
        raise ValueError("Unexpected acceptance for changed import")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", nargs="?", type=Path)
    parser.add_argument("--raw", action="store_true",
                        help="Candidate preserves the full getOptionDecls view for runtime use")
    parser.add_argument("--negative-controls", type=Path, metavar="BASE_ORDER_JSON",
                        help="Check deliberately damaged copies of the two baseline reports")
    parser.add_argument("--failed-abi", type=Path, metavar="ARCHIVED_JSON",
                        help="Also check the saved failure profile of the discarded build")
    args = parser.parse_args()
    original, configs = verify(args.baseline, False)
    if args.negative_controls:
        negative_controls(args.baseline, args.negative_controls)
    if args.failed_abi:
        verify(args.failed_abi, True, True, True)
    if args.candidate:
        candidate, again = verify(args.candidate, True, args.raw)
        require(configs == again, "different Lake configurations")
        for key, row in candidate.items():
            for field in ("lake_diagnostics", "lake_exit", "plugins", "dynlibs", "sha256"):
                require(row[field] == original[key][field], key, field, "batch drift")
    print(f"Verified {len(original)} pairs of runs and {2 * len(original)} option comparisons per version")
