-- SPDX-License-Identifier: MIT
import Init

variable {α : Type} (xs : Array α) (i j k : Nat) (f : List α → Nat)

-- The isolated equation already follows directly from two library theorems.
example : (xs.drop i).toList = xs.toList.drop i :=
  Array.toList_extract.trans List.drop_eq_extract.symm

example : f (xs.drop i).toList = f (xs.toList.drop i) := by
  simp only [Array.toList_extract, Array.size_eq_length_toList, ← List.drop_eq_extract]

-- This is the four-argument recipe. No setup, new declarations or attributes.
example : ((xs.drop i).take j).toList = (xs.toList.drop i).take j := by
  simp only [Array.toList_extract, Array.size_eq_length_toList, List.extract, ← List.drop_eq_extract] <;> simp

example : ((xs.take i).drop j).toList = (xs.toList.take i).drop j := by
  simp only [Array.toList_extract, Array.size_eq_length_toList, List.extract, ← List.drop_eq_extract] <;> simp

example : (((xs.drop i).extract j k).drop i).toList = ((xs.toList.drop i).extract j k).drop i := by
  simp only [Array.toList_extract, Array.size_eq_length_toList, List.extract, ← List.drop_eq_extract] <;> simp

example (P : List α → Prop) (h : P (xs.drop i).toList) : P (xs.toList.drop i) := by
  simp only [Array.toList_extract, Array.size_eq_length_toList, List.extract, ← List.drop_eq_extract] at h
  guard_hyp h :ₛ P (xs.toList.drop i)
  exact h

set_option trace.Meta.Tactic.simp.rewrite true in
example : ((xs.drop i).drop j).toList = xs.toList.drop (i + j) := by
  simp only [Array.toList_extract, Array.size_eq_length_toList, List.extract, ← List.drop_eq_extract] <;> simp
