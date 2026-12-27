"""Compare the stock and experimental reports, including residual disagreements.

SPDX-License-Identifier: MIT
"""
import argparse
import json
from pathlib import Path

import check_entries
import check_reports
import trace_dependency
from check_reports import require


def read(directory, tag):
    def get(kind):
        return directory / f"{tag}-{kind}.json"
    data = {mode: check_reports.read_report(get(mode)) for mode in ("ir", "native")}
    for kind in ("entrypoints", "trace", "boundaries"):
        data[kind] = json.loads(get(kind).read_text())
    for key in ("lean", "lake"):
        require(len({d[key] for d in data.values()}) == 1, f"{tag} has different {key} versions")
    stock = tag == "base"
    for mode in ("ir", "native"):
        ui = data[mode]
        require(ui["mode"] == mode, f"{tag} wrong mode")
        require(ui["expectation"] == ("baseline" if stock else "parity"), f"{tag} wrong expectations")
        for kind, modules in (("trace", ["DOrdinary", "DMeta"]), ("boundaries", ["PUse", "TUse"])):
            require([x["module"] for x in data[kind][mode]] == modules, f"{tag} missing {kind} case")
    check_entries.verify(data["entrypoints"], "baseline" if stock else "split")
    trace_dependency.validate(data["trace"], "leak")
    check_boundaries(data["boundaries"], stock)
    return data


def check_boundaries(data, stock):
    key = "trace.Meta.z12732Child"
    for mode in ("ir", "native"):
        native = mode == "native"
        private, trace = data[mode]
        for case in (private, trace):
            require(case["lake_exit"] == int(not native) and case["watchdog_exit"] == 0, case)
            require(case["verified_files"] == ["bin/lean", "lib/lean/libleanshared.so"], case)
            require(bool(case["project_libraries"]) == native, case)
        unknown = "(interpreter) unknown declaration '_private.PProvider.0.z12732Private'"
        require(private["lake_messages"] == (["info: PUse.lean:4:0: Nat : Type"] if native else
                                             [f"error: PUse.lean:1:0: {unknown}"]), private)
        require(private["lsp"] == [{"line": 4, "severity": 3, "message": "Nat : Type"}], private)
        expected = [f"info: TUse.lean:4:0: Inherited trace child = {str(native).lower()}"]
        if not native:
            expected.append(f"error: TUse.lean:9:0: Unknown option `{key}`")
        expected.append("info: TUse.lean:10:0: Nat : Type")
        require(trace["lake_messages"] == expected, trace)
        diag = [{"line": 4, "severity": 3, "message": "Inherited trace child = true"}]
        if not native and not stock:
            diag.append({"line": 9, "severity": 1, "message": f"Unknown option `{key}`"})
        diag.append({"line": 10, "severity": 3, "message": "Nat : Type"})
        require(trace["lsp"] == diag, trace)


def compare(base, patched):
    result = {}
    for mode in ("ir", "native"):
        old, new = base[mode], patched[mode]
        require(old["sources"] == new["sources"], "Different UI sources")
        retained = 0
        for a, b in zip(old["cases"], new["cases"], strict=True):
            module = a["module"]
            for k in ("module", "import", "worker", "checks_lake_lsp", "lake_error_headers"):
                require(a[k] == b[k], f"{module} changed {k}")
            for before, after in zip(a["rows"], b["rows"], strict=True):
                if before["lake"] != "unknown":
                    require(before == after, f"{module} lost or changed a legitimate setting or hover")
                    retained += 1
            for name, item in b["items"].items():
                require(a["items"][name] == item, f"{module} changed completion for {name}")
        result[mode] = {"base": check_reports.totals(old), "patched": check_reports.totals(new),
                        "unchanged_rows_with_a_known_key": retained}
    require(base["entrypoints"]["sources"] == patched["entrypoints"]["sources"],
            "Different entrypoint sources")
    for a, b in zip(base["entrypoints"]["cases"], patched["entrypoints"]["cases"], strict=True):
        for k in ("lake", "cli_weak", "cli_strict"):
            require(a[k] == b[k], f"{a['module']} changed {k}")
    result["entrypoints"] = "4 paired cases. Front-end parity with separate raw IO access."
    result["known_limits"] = [
        "Private provider header still fails only in the interpreted build.",
        "Independent trace inheritance state still differs under ordinary interpreted import.",
        "A third-party initializer reading this state can still choose different option keys.",
    ]
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--directory", type=Path, default=Path.cwd(),
                   help="directory containing base-*.json and patched-*.json")
    args = p.parse_args()
    print(json.dumps(compare(read(args.directory, "base"), read(args.directory, "patched")), indent=2))
