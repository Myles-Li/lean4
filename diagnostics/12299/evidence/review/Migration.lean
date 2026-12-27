-- SPDX-License-Identifier: MIT
-- Keep the legacy expression local to the proof when a later step needs it.
import Init
set_option autoImplicit false
universe u
variable {α : Type u} (xs : Array α) (i : Nat) (P : List α → Prop)

example (h : P (xs.toList.drop i)) : P (xs.drop i).toList := by
  simp only [Array.drop_eq_extract, Array.toList_extract, List.extract_eq_take_drop]
  rw [List.take_of_length_le (by simp)]
  exact h

example (l : List α) : (l.toArray.drop i).toList =
    (l.drop i).take (l.length - i) := by
  simp only [Array.drop_eq_extract, Array.toList_extract, List.extract_eq_take_drop,
    List.toList_toArray, List.size_toArray]
