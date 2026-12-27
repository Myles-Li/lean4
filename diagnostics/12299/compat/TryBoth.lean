-- SPDX-License-Identifier: MIT
import ArraySlice
import DirectSlices

/-!
On stock Lean, import either helper separately or open both scopes.
No simp attribute is required. The last example depends on the original shape.
-/

open scoped ArraySlice DirectSlices

variable {α : Type u} {n : Nat} (xs : Array α) (v : Vector α n) (i j k : Nat)

-- The quantified premise used in End.lean.
example : ∀ (a : Array Nat) (i : Nat), (a.drop i).toList = a.toList.drop i :=
  fun _ _ => ArraySlice.toList_drop_eq_drop

-- One drop usually needs only the existing lemma.
example : (xs.drop i).toList = xs.toList.drop i := by
  simp [List.take_of_length_le]

example : (((xs.drop i).extract j k).take i).toList =
    ((xs.toList.drop i).extract j k).take i := by simp_via_list

example : ((v.toArray.take i).drop j).toList = (v.toList.take i).drop j := by
  simp_via_list

example : ((xs.drop i).take j).size = ((xs.toList.drop i).take j).length := by
  first | simp_array_slices | simp_via_list

example : ((xs.take (xs.size - 1)).drop i).toList = xs.pop.toList.drop i := by
  first | simp_via_list | simp_array_slices

-- Ordinary simp and the following rewrite still work after both imports.
example (P : List α → Prop) (h : P (xs.toList.drop i)) : P (xs.drop i).toList := by
  simp
  rw [List.take_of_length_le (by simp)]
  exact h
