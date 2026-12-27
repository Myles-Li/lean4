# SPDX-License-Identifier: MIT
"""Frozen, deterministic slice goals for leanprover/lean4#12299."""
import hashlib
import json
from collections import Counter
from typing import NamedTuple


class Case(NamedTuple):
    group: str
    lhs: str
    rhs: str

    def statement(self):
        if self.group.startswith('shape_'):
            return f"(h : P ({self.lhs})) : P ({self.rhs})"
        return f": {self.lhs} = {self.rhs}"

    def attempt(self):
        if self.group.startswith('shape_'):
            return "by simp at h <;> exact h"
        return "by simp"


HEADER = """-- SPDX-License-Identifier: MIT
import Init
set_option autoImplicit false
variable {α : Type} {n : Nat} (a b : Array α) (v : Vector α n)
variable (i j k : Nat) (g : Nat → Nat) (f : α → α) (x : α)
variable (s : List α) (P : List α → Prop)
"""
TRAILER = '#check Nat.succ\n'


def slices(a, xs, steps):
    """Array version, corresponding list version, and array written with extract."""
    old = a
    for step in steps:
        op, *params = step
        a = f"({a}.{op} {' '.join(params)})"
        xs = f"({xs}.{op} {' '.join(params)})"
        if op == "drop":
            params = params + [old + ".size"]
        elif op == "take":
            params = ["0"] + params
        else:
            assert op == "extract"
        old = f"({old}.extract {' '.join(params)})"
    return a, xs, old


def cases(split):
    assert split in ("dev", "held")
    held = split == "held"
    base = "(a ++ b)" if held else "a"
    cutoff = f"({base}.size + {'g i' if held else '1'})"
    for op, terminal in (("drop", "[]"), ("take", base + ".toList")):
        for index, expected in (("0", base + ".toList" if op == "drop" else "[]"),
                                (base + ".size", terminal), (cutoff, terminal)):
            yield Case("bounds", f"({base}.{op} {index}).toList", expected)
        empty = "(#[] : Array α)"
        yield Case("bounds", f"({empty}.{op} {'(g j)' if held else 'i'}).toList", "[]")

    # Each row changes both the slice and what is done with it. Held rows involve
    # different syntax, even after renaming all the variables.
    D, T, E = "drop", "take", "extract"
    plans = (
        [(D, "i"), (T, "j")],
        [(T, "i"), (D, "j")],
        [(D, "(i + j)")],
        [(T, "(g i)")],
        [(D, "i"), (D, "i")],
        [(T, "j"), (T, "j")],
        [(D, "j"), (T, "(i - j)"), (D, "k")],
        [(T, "i"), (D, "(g k)"), (T, "j")],
    ) if not held else (
        [(T, "(g k)"), (D, "(i + j)"), (T, "i"), (D, "i")],
        [(D, "(min i j)"), (T, "(max i j)"), (D, "(g k)")],
        [(T, "k"), (D, "j"), (D, "(i - k)")],
        [(D, "k"), (T, "(i + k)"), (T, "(g j)")],
        [(T, "(i - k)"), (D, "j"), (T, "k"), (D, "(g i)")],
        [(D, "(g j)"), (T, "(i * k)"), (D, "(j + i)"), (T, "k")],
        [(T, "i"), (D, "(g i)"), (T, "j"), (D, "k"), (T, "j")],
        [(D, "i"), (T, "j"), (D, "(g k)"), (T, "i"), (D, "j"), (T, "k")],
    )
    sources = (
        "(a ++ b)", "(a.push x)", "a.reverse", "(a.map f)",
        "s.toArray", "((a.take i) ++ b)", "((a.drop j).map f)", "(a.extract i j)",
    ) if not held else (
        "((a ++ b).map f)", "((a.push x).reverse)", "(a.reverse ++ b)", "((a.map f).push x)",
        "(s.reverse.toArray.push x)", "(b ++ (a.drop (g k)))", "((a.take k).reverse)", "((a.extract j i).map f)",
    )
    indices = ("i", "(Nat.succ i)", "(i + j)", "(i - k)", "(g j)", "(i * 2)", "(max (g k) j)", "(min i j)") if not held else (
        "(i + g k)", "(j * k)", "(max i k)", "(g (g j))", "(g i - k)", "(g (min i j))", "(i + j + k)", "(g j + g i)")
    for r, (steps, src, idx) in enumerate(zip(plans, sources, indices)):
        arr, lst, old = slices(src, f"{src}.toList", steps)
        yield Case("source", arr + ".toList", lst)
        yield Case("legacy_extract", arr + ".toList", old + ".toList")
        yield Case("legacy_take", f"({src}.drop {idx}).toList",
                   f"List.take ({src}.size - {idx}) (List.drop {idx} {src}.toList)")
        arr, lst, old = slices(base, base + ".toList", steps)
        yield Case("getElem?", f"{arr}.toList[k]?", f"{lst}[k]?")
        yield Case("size", arr + ".size", lst + ".length")
        yield Case("roundtrip", arr + ".toList.toArray", arr)
        va, vl, _ = slices("v.toArray", "v.toList", steps)
        yield Case("vector", va + ".toList", vl)
        mixed = steps[:]
        mixed.insert(r % (len(steps) + 1), (E, "k", "(g i)" if held else "j"))
        ea, el, _ = slices(base, base + ".toList", mixed)
        yield Case("mixed_extract", ea + ".toList", el)
        if held:
            # Expand midway, then keep the outer slice syntax unchanged.
            mid = len(steps) // 2
            _, _, inner = slices("a", "a.toList", steps[:mid])
            partial, _, _ = slices(inner, "s", steps[mid:])
            full, _, _ = slices("a", "a.toList", steps)
            yield Case("legacy_partial", full + ".toList", partial + ".toList")
        # Matched, one-sided probes. No rewriting of the expected type.
        lhs = f"(a.drop {idx}).toList"
        short = f"List.drop {idx} a.toList"
        yield Case("shape_drop", lhs, short)
        yield Case("shape_old", lhs, f"List.take (a.size - {idx}) ({short})")

    vals = "(#[2, 5, 3] : Array Nat)" if held else "(#[1, 4] : Array Nat)"
    last = 3 if held else 4
    length = 3 if held else 2
    yield Case("negative", f"({vals}.drop {length - 1}).toList", "[]")
    yield Case("negative", f"({vals}.take {length}).toList", f"[{last}]")
    yield Case("negative", f"({vals}.drop {length}).toList[0]?", f"some {last}")
    yield Case("negative", f"(({vals}.take 1).drop 1).size", "1")


def named(split):
    data = list(cases(split))
    assert len(data) == len(set(c.statement() for c in data))
    return {f"{split}_{i:03d}": c for i, c in enumerate(data, 1)}


def attempt_line(name, case):
    return f"theorem {name} {case.statement()} := {case.attempt()}\n"


def source(split):
    return HEADER + "".join(attempt_line(n, c) for n, c in named(split).items()) + TRAILER


def manifest():
    out = {}
    seen = set()
    for split in ("dev", "held"):
        data = named(split)
        goals = {c.statement() for c in data.values()}
        assert not goals & seen
        seen |= goals
        out[split] = dict(
            cases=len(data), by_group=Counter(c.group for c in data.values()),
            sha256=hashlib.sha256(source(split).encode()).hexdigest())
    return out


if __name__ == "__main__":
    print(json.dumps(manifest(), sort_keys=True, indent=2))
