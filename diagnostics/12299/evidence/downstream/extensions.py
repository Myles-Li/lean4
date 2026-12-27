"""Supplementary checks selected after the initial downstream manifest."""


def short_bodies(inputs, *, aid, shorten, port, adaptations):
    """Keep the upstream statements. Selectively supply facts outside the default simp set."""
    he = inputs["HumanEval70.lean"].decode().splitlines(keepends=True)
    lj = inputs["LJ0077.lean"].decode().splitlines(keepends=True)
    # The ported answer omits references to these two parameters even before the proof.
    split = "".join(lj[1:7] + lj[16:28]).replace(
        "(h_precond : splitArray_precond list l) : ", "(_h_precond : splitArray_precond list l) : ")
    prefix = "module\n" + ("import ArraySlice\nopen scoped ArraySlice\n" if aid else "")
    cases = {
        "Drop": ("".join(he[194:196]), "List.Pairwise.toList_arrayDrop"),
        "Count": ("".join(he[209:216]), "Array.count_drop_one"),
        "Split": (split, "splitArray_spec_satisfied"),
    }

    def proof(tag, kind, body):
        statement, decl = cases[kind]
        data = f"{prefix}{statement}  {body}\n#print axioms {decl}\n"
        return tag + kind + ".lean", data.encode()

    if not aid:
        yield proof("Hint", "Drop", "simpa [List.take_of_length_le] using h.drop (i := i)")
        yield proof("Hint", "Count", "simp [← count_toList, List.take_of_length_le, List.count_tail, head?_toList]")
        yield proof("Hint", "Split", "simp [splitArray, List.take_of_length_le]")
        yield proof("Plain", "Count", "simp [← count_toList, List.count_tail, head?_toList]")
        yield proof("Plain", "Split", "simp [splitArray]")
        return

    # Import + open scoped, original tactics intact. Then replace only the three slice proofs.
    def with_import(data):
        return data.replace(b"module\n", prefix.encode(), 1)

    yield "HumanEval70Import.lean", with_import(port(he))
    drop = "rw [ArraySlice.toList_drop_eq_drop]; exact h.drop"
    count = "simp [← count_toList, ↓ ArraySlice.toList_drop_eq_drop, List.count_tail, head?_toList]"
    use = shorten(he)
    use[196] = f"  {drop}\n"
    use[216:218] = [f"  {count}\n", ""]
    yield "HumanEval70Use.lean", with_import(port(use))
    for name, data in adaptations(inputs):
        if name in {"OldTake.lean", "OldDrop.lean", "OldCount.lean", "ShortTake.lean",
                    "ShortDrop.lean", "ShortCount.lean"}:
            yield name, prefix.encode() + data
    yield proof("Use", "Drop", drop)
    yield proof("Use", "Count", count)
    yield proof("Post", "Count", count.replace("↓ ", ""))
    yield proof("Bare", "Drop", "simp_array_slices")
    yield proof("Bare", "Count", "simp_array_slices")
    yield proof("Use", "Split", "unfold splitArray_postcond splitArray\n  simp_array_slices")
    yield proof("Pre", "Split", "unfold splitArray_postcond splitArray\n  simp [↓ ArraySlice.toList_drop_eq_drop]")


def coeff_cases(inputs, *, aid):
    """Build the isolated proof chain from the pinned declarations in LeviCivita/Core.lean."""
    lines = inputs["Core.lean"].decode().splitlines(keepends=True)
    header = "".join(lines[:2] + lines[25:45] + lines[68:69] + lines[758:759] + lines[1356:1358] +
                     lines[1363:1380] + lines[1419:1422])
    checks = ("".join(lines[1433:1447]) + "\n#print axioms coeffAtExp_extract\n" +
              "#print axioms coeffAtExp_extract_cons\nend Proofs\nend LC\nend LeviCivita.Core\n")
    if aid:
        header = "import ArraySlice\n" + header.replace("open Std.Do\n", "open Std.Do\nopen scoped ArraySlice\n")
    first = "  rw [coeffAtExp, ← Array.foldl_toList]\n  "
    bodies = {"Old": "".join(lines[1422:1431]), "Plain": first + "simp"}
    if aid:
        bodies.update(Use=first + "simp_array_slices",
                      Explicit="  rw [coeffAtExp, ← Array.foldl_toList, ArraySlice.toList_drop_eq_drop]")
    else:
        bodies.update(Hint=first + "simp [List.take_of_length_le]",
                      Pre="  simp [coeffAtExp, ↓ ← Array.foldl_toList, List.take_of_length_le]",
                      Post="  simp [coeffAtExp, ← Array.foldl_toList, List.take_of_length_le]",
                      Stable="  rw [coeffAtExp, ← Array.foldl_toList, Array.toList_extract,\n" +
                             "    Array.size_eq_length_toList, ← List.drop_eq_extract]")
    for kind, body in bodies.items():
        yield "Coeff" + kind + ".lean", (header + body + "\n" + checks).encode()
