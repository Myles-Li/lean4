-- SPDX-License-Identifier: MIT
module

/-!
Opt-in closing tactic for leanprover/lean4#12299, for Lean's extract-based
array API. Open the DirectSlices scope. No global simp rules are changed.
-/

public section

namespace DirectSlices

-- Expand in a small simp set. Recover the length of the suffix so that
-- List.take_length applies. Keep the ordinary simp rules in a separate pass.
scoped macro "simp_via_list" : tactic =>
  `(tactic| solve
    | simp only [↓ Array.toArray_toList, Array.size_eq_length_toList, Array.toList_extract,
                 List.extract, Nat.sub_zero, List.drop_zero, ← List.length_drop, List.take_length,
                 Vector.toList_toArray, List.take_of_length_le, Nat.le_add_right] <;> simp
    | simp)

end DirectSlices
