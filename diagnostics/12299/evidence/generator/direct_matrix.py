# SPDX-License-Identifier: MIT
"""Cross-check closing tactics and produce a complete case-by-case table."""
import csv
import json
from pathlib import Path
import sys
from cases import TRAILER
from certify import with_axioms
from run import audit, require, validate
from direct import OPEN, SHA, lines, outcomes, reference
from matrix import check_staged
from scoped import STAGED_SHA, IMPORTED
from verified import corrected
from family import HEADER, build, attempt_line


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def extra_checks(row, staged=False):
    text, names = corrected()
    validate(row["validity"], text)
    audit(row["validity"], names)
    if staged:
        require(row["module_sha256"] == STAGED_SHA, "staged source mismatch")
    head = IMPORTED if staged else HEADER
    decls = {n: attempt_line(n, c) for n, (c, _) in build().items()}
    if staged:
        decls = {n: d.replace(":= by simp\n", ":= by simp_array_slices\n") for n, d in decls.items()}
    validate(row["attempts"], head + "".join(decls.values()) + TRAILER)
    failed = {m["pos"]["line"] for m in row["attempts"]["messages"] if m["severity"] == "error"}
    passed = [n for r, n in enumerate(decls, len(head.splitlines()) + 1) if r not in failed]
    require(set(passed) == {n for n, s in row["statuses"].items() if s == "closed"}, "mapping error")
    validate(row["replay"], with_axioms(head + "".join(decls[n] for n in passed), passed))
    audit(row["replay"], passed)


def direct_checks(base, row, entries):
    require(row["version"] == base["version"] and row["module_sha256"] == SHA, "version mismatch")
    require(row["baseline_sha256"] == base["attempts"]["input_sha256"], "baseline digest")
    require(row["compile"]["exit"] == 0, "module did not compile")
    for key in ("ordinary", "tactic"):
        data = row[key]
        decls = lines(entries, key == "tactic")
        validate(data["attempts"], OPEN + "".join(decls.values()) + TRAILER)
        status = outcomes(data["attempts"], entries, decls)
        require(status == data["statuses"], "inconsistent statuses")
        passed = [n for n in decls if status[n] == "closed"]
        validate(data["replay"], with_axioms(OPEN + "".join(decls[n] for n in passed), passed))
        require(audit(data["replay"], passed) == data["replay"]["axioms"], "wrong axiom summary")
    def diag(r, offset):
        return sorted((m["pos"]["line"] - offset, m["kind"], m["severity"], m["data"])
                      for m in r["attempts"]["messages"])
    require(row["ordinary"]["statuses"] == base["statuses"], "changed ordinary outcomes")
    require(diag(row["ordinary"], 2) == diag(base, 0), "changed ordinary diagnostics")
    old = {n for n in status if base["statuses"][n] == "closed"}
    new = set(passed)
    require(row["tactic"]["gained"] == sorted(new - old), "gain mismatch")
    require(row["tactic"]["lost"] == sorted(old - new), "loss mismatch")


def main():
    out = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    out.writerow(["case", "group", "stock", "staged", "direct_imported", "direct", "claim"])
    for split in ("dev", "held", "extra"):
        prefix = "extra/" if split == "extra" else split + "-"
        base, staged, direct = [read(prefix + k + ".json") for k in ("stock", "staged", "direct")]
        entries = reference(split, base)
        if split == "extra":
            extra_checks(base)
            extra_checks(staged, True)
            staged_status = staged["statuses"]
        else:
            check_staged(base, staged)
            staged_status = staged["tactic"]["statuses"]
        direct_checks(base, direct, entries)
        for n, c in entries.items():
            statuses = [base["statuses"][n], staged_status.get(n, "n/a"),
                        direct["ordinary"]["statuses"][n], direct["tactic"]["statuses"].get(n, "n/a")]
            if c.group == "negative":
                require("closed" not in statuses, "accepted false claim")
            out.writerow([n, c.group, *statuses, c.statement()])


if __name__ == "__main__":
    main()
