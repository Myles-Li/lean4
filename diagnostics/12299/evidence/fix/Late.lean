-- SPDX-License-Identifier: MIT
import DirectSlices

open scoped DirectSlices
variable {α : Type u} (xs : Array α) (i : Nat) (l : List α)

-- The first two examples have no local simp extensions.
example : ((xs.take (xs.size - 1)).drop i).toList = xs.pop.toList.drop i := by simp_via_list
example : (xs.drop i).toList.reverse.dropLast = (xs.toList.drop i).tail.reverse := by simp_via_list

-- Isolate the second simplification pass, without arrays.
example : l.reverse.dropLast = l.tail.reverse := by simp
example : l.reverse.dropLast = l.tail.reverse := by simp [List.dropLast_eq_take]

-- A user choosing dropLast as the representative.
theorem trimOne {ys : List α} :
    ys.take (ys.length - 1) = ys.dropLast := List.dropLast_eq_take.symm

attribute [local simp] trimOne

example : (xs.drop i).toList ++ l.dropLast = xs.toList.drop i ++ l.take (l.length - 1) := by simp_via_list
example : l.dropLast = l.take (l.length - 1) := by simp
example : l.dropLast = l.take (l.length - 1) := by simp [List.dropLast_eq_take]
