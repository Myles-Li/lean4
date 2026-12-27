# SPDX-License-Identifier: MIT
"""Independent of the tested simp attributes. Keep this out of the scoring process."""
import re
from cases import HEADER, TRAILER, named


LEMMAS = """
theorem checkDrop (u : Array α) (m : Nat) : (u.drop m).toList = u.toList.drop m := by
  rw [Array.drop_eq_extract, Array.toList_extract, List.extract_eq_take_drop]
  apply List.take_of_length_le
  rw [List.length_drop, Array.length_toList]
  exact Nat.le_refl _
theorem checkTake (u : Array α) (m : Nat) : (u.take m).toList = u.toList.take m := by
  rw [Array.take_eq_extract, Array.toList_extract, List.extract_eq_take_drop,
      Nat.sub_zero, List.drop_zero]
"""


def solution(c):
    if c.group.startswith("shape"):
        rules = "checkDrop" if c.group == "shape_drop" else (
            "Array.drop_eq_extract, Array.toList_extract, List.extract_eq_take_drop")
        return f"simpa only [{rules}] using h"
    if c.group == "bounds":
        op = "drop" if ".drop " in c.lhs else "take"
        first = f"check{op.title()}"
        if "#[]" in c.lhs:
            return f"rw [{first}, Array.toList_empty, List.{op}_nil]"
        if c.lhs.endswith(" 0).toList"):
            return f"rw [{first}, List.{op}_zero]"
        lemma = "drop_eq_nil_of_le" if op == "drop" else "take_of_length_le"
        step = "Nat.le_add_right _ _" if ".size + " in c.lhs else "Nat.le_refl _"
        return f"rw [{first}]\n  apply List.{lemma}\n  rw [Array.length_toList]\n  exact {step}"
    if c.group == "roundtrip":
        return "exact Array.toArray_toList"
    if c.group == "legacy_take":
        return "simp only [Array.drop_eq_extract, Array.toList_extract, List.extract_eq_take_drop]"
    if c.group in ("legacy_extract", "legacy_partial"):
        rs = [f"Array.{op}_eq_extract" for op in ("drop", "take") if f".{op} " in c.lhs]
        return "simp only [" + ", ".join(rs) + "]"
    rs = ["check" + op.title() for op in ("drop", "take") if f".{op} " in c.lhs]
    if c.group == "mixed_extract":
        # Give rw the outermost operation first. The extract theorem also
        # matches reducible take/drop terms at some transparency settings.
        lemmas = {"drop": "checkDrop", "take": "checkTake", "extract": "Array.toList_extract"}
        ops = re.findall(r"\.(drop|take|extract) ", c.lhs)
        return "rw [" + ", ".join(lemmas[o] for o in reversed(ops)) + "]"
    if c.group == "vector":
        rs.append("Vector.toList_toArray")
    start = "rw [← Array.length_toList]\n  " if c.group == "size" else ""
    return start + "simp only [" + ", ".join(rs) + "]"


def with_axioms(text, names):
    return text + "".join(f"#print axioms {name}\n" for name in names) + TRAILER


def certificate(split):
    text = HEADER + LEMMAS
    names = ["checkDrop", "checkTake"]
    for name, c in named(split).items():
        names.append(name)
        if c.group == "negative":
            text += f"theorem {name} : ¬ ({c.lhs} = {c.rhs}) := by decide\n"
        else:
            text += f"theorem {name} {c.statement()} := by\n  {solution(c)}\n"
    return with_axioms(text, names), names
