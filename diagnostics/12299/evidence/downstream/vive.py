"""Generate full-module follow-ups to the original Vive holdout. Input blobs are pinned."""


def adapt_api(data):
    lines = data.decode().splitlines(keepends=True)
    lines[146] = lines[146].replace("Subarray.size,", "Subarray.size_eq,")
    lines[150] = ("  by rw [materialize, ← Subarray.foldl_toList, "
                  "Subarray.toList_eq, Array.foldl_toList]\n")
    lines[224:224] = [f"#print axioms {name}\n" for name in
                      ("size_materialize", "foldSlice", "splice_eq_updateRun")]
    return "".join(lines).encode()


def vive_clients(inputs):
    """Keep definitions and theorem types. Share the version fixes across all five variants."""
    for file in ("Cursor", "Operations", "Rotation", "IndexedBuffer"):
        data = inputs[file + ".lean"]
        if file == "Operations":
            data = adapt_api(data)
        base = data.decode().replace("if_pos ", "ite_eq_left ").splitlines(keepends=True)
        if file == "IndexedBuffer":
            base[45] = base[45].replace("Array.getElem?_replicate, ", "")
            base[56] = base[56].replace("simpa using List.set_set_perm", "simpa using! List.set_set_perm")
        if file != "Operations":
            theorem = {"Cursor": "startAt_eq_startAtArray", "Rotation": "rotateOccupied_eq",
                       "IndexedBuffer": "reverseRange_ok"}[file]
            pos = -2 if file == "Cursor" else -1
            base[pos:pos] = [f"#print axioms {theorem}\n"]
        for mode in ("Old", "Compact", "Short", "Import", "Use"):
            lines = base.copy()
            if mode not in ("Old", "Import"):
                hints = {"Compact": ", List.take_of_length_le", "Short": "",
                         "Use": ", ↓ ArraySlice.toList_drop_eq_drop"}[mode]
                if file == "Cursor":
                    lines[49] = "    simp\n"
                    lines[54] = "    simp [Unread.ofList" + hints + "]\n"
                    if mode == "Use":
                        lines[54] = "    unfold Unread.ofList\n    simp_array_slices\n"
                elif file == "Operations":
                    lines[89] = "    simpa [splice" + hints + ",\n"
                elif file == "Rotation":
                    lines[35] = "    simp [splice" + hints + ", List.drop_take, List.take_take,\n"
                else:
                    lines[110] = "  simp [splice" + hints + ", Nat.add_sub_cancel_left]\n"
            if mode in ("Import", "Use"):
                first = next(i for i, line in enumerate(lines) if line.startswith("import "))
                lines.insert(first, "import ArraySlice\n")
                ns = next(i for i, line in enumerate(lines) if line.startswith("namespace "))
                lines.insert(ns, "open scoped ArraySlice\n")
            yield file + mode + ".lean", "".join(lines).encode()


def warning_clients(inputs):
    """After finding strict regressions, test a change that works on all three libraries."""
    for name, data in vive_clients(inputs):
        if not name.endswith("Old.lean") or name.startswith("Operations"):
            continue
        target = name.removesuffix("Old.lean")
        s = data.decode().splitlines(keepends=True)
        convert = "Array.toList_extract, Array.size_eq_length_toList, ← List.drop_eq_extract"
        if target == "Cursor":
            s[54] = "    simp only [Unread.ofList, " + convert + "]\n"
        elif target == "Rotation":
            s[35] = ("    simp only [splice, Array.toList_append, " + convert + "]\n"
                     "    simp [List.drop_take, List.take_take,\n")
        elif target == "IndexedBuffer":
            s[110] = ("  simp only [splice, Array.toList_append, " + convert + "]\n"
                      "  simp [Nat.add_sub_cancel_left]\n")
        yield target + "Explicit.lean", "".join(s).encode()
