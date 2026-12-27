-- SPDX-License-Identifier: MIT
-- A client after importing unmodified Batteries and the staged aid together.
import Batteries.Data.Array.Scan
import Batteries.Data.Array.Lemmas
import ArraySlice

open scoped ArraySlice

variable {α : Type u} (xs : Array α) (i j : Nat)
example : (xs.drop i).toList = xs.toList.drop i := Array.toList_drop xs i
example : ((xs.drop i).take j).toList = (xs.toList.drop i).take j := by simp_array_slices
example : ((xs.drop i).take j).toList =
    (xs.extract i (min (i + j) xs.size)).toList := by simp_array_slices
example (P : List α → Prop) (h : P (xs.drop i).toList) : P (xs.toList.drop i) := by
  simp only [↓ ArraySlice.toList_drop_eq_drop] at h
  guard_hyp h :ₛ P (xs.toList.drop i)
  exact h

#check Array.toList_drop
#print axioms Array.getElem_scanr
#print axioms ArraySlice.toList_drop_eq_drop
