# SPDX-License-Identifier: MIT
"""A fixed second batch of hand-written contexts, with explicit proof plans."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from cases import Case, HEADER, TRAILER, attempt_line, named
from certify import LEMMAS, with_axioms


def build():
    # D, T and E rewrite the outermost array-to-list slice.
    # L and R cancel the two kinds of round trip. Z empties a prefix.
    rows = [
        ("predicate", "P (a.drop (i + 1)).toList", "P (a.toList.drop (i + 1))", "D"),
        ("predicate", "P ((a.take j).drop i).toList", "P ((a.toList.take j).drop i)", "DT"),
        ("predicate", "P ((a.drop i).take j).toList", "P ((a.toList.drop i).take j)", "TD"),
        ("predicate", "P ((a.drop j).toList ++ s)", "P (a.toList.drop j ++ s)", "D"),
        ("predicate", "P (s ++ (a.take k).toList)", "P (s ++ a.toList.take k)", "T"),
        ("predicate", "P ((a.drop i).toList.map f)", "P ((a.toList.drop i).map f)", "D"),

        ("lists", "((s.toArray.take j).drop i).toList", "(s.take j).drop i", "DTL"),
        ("lists", "((s.toArray.drop i).take k).toList", "(s.drop i).take k", "TDL"),
        ("lists", "((x :: s).toArray.drop k).toList", "(x :: s).drop k", "DL"),
        ("lists", "((s ++ a.toList).toArray.take k).toList", "(s ++ a.toList).take k", "TL"),
        ("lists", "((s.map f).toArray.drop j).toList", "(s.map f).drop j", "DL"),
        ("lists", "((s.take k).toArray.drop j).toList", "(s.take k).drop j", "DL"),

        ("reverse", "a.toList.drop (i + k)", "(a.drop (i + k)).toList", "D"),
        ("reverse", "(a.toList.take k).drop (i + j)", "((a.take k).drop (i + j)).toList", "DT"),
        ("reverse", "(a.toList.drop i).take (g k)", "((a.drop i).take (g k)).toList", "TD"),
        ("reverse", "s.drop (g i)", "(s.toArray.drop (g i)).toList", "DL"),
        ("reverse", "(s.take (j + k)).drop k", "((s.toArray.take (j + k)).drop k).toList", "DTL"),
        ("reverse", "P ((s.drop k).take i)", "P ((s.toArray.drop k).take i).toList", "TDL"),

        ("extract", "((s.toArray.extract j k).drop i).toList", "(s.extract j k).drop i", "DEL"),
        ("extract", "((s.toArray.take i).extract j k).toList", "(s.take i).extract j k", "ETL"),
        ("extract", "((a.drop i).extract j (g k)).toList.reverse", "((a.toList.drop i).extract j (g k)).reverse", "ED"),
        ("extract", "P ((a.extract k i).take j).toList", "P ((a.toList.extract k i).take j)", "TE"),
        ("extract", "P ((a.take k).extract i j).toList", "P ((a.toList.take k).extract i j)", "ET"),
        ("extract", "s ++ ((b.extract i j).drop k).toList", "s ++ (b.toList.extract i j).drop k", "DE"),

        ("consumers", "(a.drop i).toList.reverse", "(a.toList.drop i).reverse", "D"),
        ("consumers", "(a.drop i).toList.head?", "(a.toList.drop i).head?", "D"),
        ("consumers", "x :: ((a.take k).drop j).toList", "x :: (a.toList.take k).drop j", "DT"),
        ("consumers", "((a.drop j).take k).toList.map f", "((a.toList.drop j).take k).map f", "TD"),
        ("consumers", "some ((a.drop i).take j).toList.toArray", "some ((a.drop i).take j)", "R"),
        ("consumers", "((b.take i).toList.toArray, s)", "(b.take i, s)", "R"),

        ("empty", "P ((a.take j).drop j).toList", "P []", "DTZ"),
        ("empty", "((a.take k).drop k).toList ++ s", "[] ++ s", "DTZ"),
        ("empty", "s ++ ((a.take i).drop i).toList", "s ++ []", "DTZ"),
        ("empty", "(((a.extract k j).take i).drop i).toList.reverse", "([] : List α).reverse", "DTZ"),
        ("empty", "x :: ((s.toArray.take k).drop k).toList", "x :: []", "DTZ"),
        ("empty", "(((b.drop k).take j).drop j).toList.head?", "(none : Option α)", "DTZ"),

        ("negative", "((#[1, 2, 3] : Array Nat).drop 1).toList.reverse", "[2, 3]", ""),
        ("negative", "([1, 2, 3] : List Nat).drop 2", "((#[1, 2, 3] : Array Nat).drop 1).toList", ""),
        ("negative", "((#[4, 8] : Array Nat).extract 1 2).toList.head?", "some 4", ""),
        ("negative", "((([4, 8] : List Nat).toArray.take 1).drop 1).toList ++ [4]", "[4, 4]", ""),
    ]
    return {f"extra_{i:02d}": (Case(group, left, right), proof)
            for i, (group, left, right, proof) in enumerate(rows, 1)}


def inputs():
    return HEADER + "".join(attempt_line(n, c) for n, (c, _) in build().items()) + TRAILER


def validity():
    rules = dict(D="checkDrop", T="checkTake", E="Array.toList_extract",
                 Z="List.drop_take_self", L="List.toList_toArray", R="Array.toArray_toList")
    src = HEADER + LEMMAS
    for n, (c, plan) in build().items():
        if c.group == "negative":
            src += f"theorem {n} : ¬ ({c.lhs} = {c.rhs}) := by decide\n"
        else:
            src += f"theorem {n} {c.statement()} := by rw [" + ", ".join(rules[p] for p in plan) + "]\n"
    names = ["checkDrop", "checkTake", *build()]
    return with_axioms(src, names), names


def canonical(lhs):
    # Textual screen only. Erase variable spelling and redundant grouping.
    lhs = re.sub(r"\b(?:i|j|k|n\d+)\b", "I", lhs)
    lhs = re.sub(r"\b(?:a|b|xs)\b", "A", lhs)
    return re.sub(r"[()\s]", "", lhs)


def freeze():
    sys.path.insert(0, str(HERE.parents[1] / "baseline"))
    from replay import CASES
    earlier = [c.lhs for split in ("dev", "held") for c in named(split).values()]
    earlier.extend(goal.split(" = ")[0] for goal in CASES.values())
    fresh = [c.lhs for c, _ in build().values()]
    overlap = set(map(canonical, earlier)) & set(map(canonical, fresh))
    if overlap or len(set(fresh)) != len(fresh):
        raise ValueError((overlap, "duplicate left side"))
    counts = Counter(c.group for c, _ in build().values())
    return dict(groups=counts, checked_earlier_rows=len(earlier), overlap=sorted(overlap),
                attempts_sha256=sha256(inputs().encode()).hexdigest(),
                validity_sha256=sha256(validity()[0].encode()).hexdigest())


if __name__ == "__main__":
    print(json.dumps(freeze(), sort_keys=True, indent=2))
