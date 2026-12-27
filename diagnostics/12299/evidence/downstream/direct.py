"""Strict clients of DirectSlices. All negative controls are kept in the result."""
from extensions import short_bodies, coeff_cases
from vive import vive_clients


def switch(data):
    text = data.decode().replace("ArraySlice", "DirectSlices").replace("simp_array_slices", "simp_via_list")
    assert "import DirectSlices\n" in text and "open scoped DirectSlices\n" in text
    return text.encode()


def direct_clients(inputs, *, shorten, port, adaptations):
    """Old clients import and open the scope, Bare invokes it directly, Use also prepares the goal."""
    for name, data in vive_clients(inputs):
        if not name.endswith("Import.lean"):
            continue
        target = name.removesuffix("Import.lean")
        original = switch(data)
        yield target + "DirectImport.lean", original
        for mode in ("Bare", "Use"):
            extra = mode == "Use"
            # Both the import and the scope add one line before each target.
            lines = original.decode().splitlines(keepends=True)
            if target == "Cursor":
                lines[49+2] = "    simp_via_list\n"
                lines[54+2] = ("    unfold Unread.ofList\n" if extra else "") + "    simp_via_list\n"
            elif target == "Operations":
                if extra:
                    lines[89+2] = ("    have tail : (cells.drop (first + items.size)).toList = "
                                   "cells.toList.drop (first + items.size) := by simp_via_list\n"
                                   "    simpa [splice, ↓ tail,\n")
                else:
                    lines[89+2:91+2] = ["    simp_via_list\n"]
            elif target == "Rotation":
                if extra:
                    lines[35+2] = "    simp only [splice, Array.toList_append, List.drop_take, List.take_take,\n"
                    lines[37+2] += "    simp_via_list\n"
                else:
                    lines[35+2:38+2] = ["    simp_via_list\n"]
            else:
                lines[110+2] = (("  simp only [splice, Array.toList_append, Array.toList_reverse]\n"
                                 if extra else "") + "  simp_via_list\n")
            yield target + "Direct" + mode + ".lean", "".join(lines).encode()
            if target == "Rotation" and extra:
                # Drop twice before simplifying the two index sums in the preparatory pass.
                lines[35+2] = lines[35+2].replace("List.drop_take,", "List.drop_take, List.drop_drop,")
                yield "RotationDirectDropDrop.lean", "".join(lines).encode()

    for name, data in short_bodies(inputs, aid=True, shorten=shorten, port=port, adaptations=adaptations):
        if name in {"HumanEval70Import.lean", "BareDrop.lean", "BareCount.lean", "UseSplit.lean"}:
            yield name, switch(data)
    for name, data in coeff_cases(inputs, aid=True):
        if name in {"CoeffOld.lean", "CoeffUse.lean"}:
            yield name, switch(data)

    he = inputs["HumanEval70.lean"].decode().splitlines(keepends=True)
    use = shorten(he)
    use[196] = ("  rw [show (xs.drop i).toList = xs.toList.drop i by simp_via_list]\n"
                "  exact h.drop\n")
    use[216:218] = [("  have tail : (xs.drop 1).toList = xs.toList.drop 1 := by simp_via_list\n"
                     "  simp [← count_toList, ↓ tail, List.count_tail, head?_toList]\n"), ""]
    yield "HumanEval70Use.lean", port(use).replace(
        b"module\n", b"module\nimport DirectSlices\nopen scoped DirectSlices\n", 1)
