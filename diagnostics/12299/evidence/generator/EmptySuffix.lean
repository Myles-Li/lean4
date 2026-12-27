-- SPDX-License-Identifier: MIT
-- The two inputs need not be related. This explains held_015 and held_016.
import Init

theorem emptySuffix {α : Type} (xs : Array α) (ys : List α) (i : Nat) :
    ((xs.take i).drop i).toList = (ys.take i).drop i := by
  have suffix (u : Array α) : (u.drop i).toList = u.toList.drop i :=
    Array.toList_extract.trans List.drop_eq_extract.symm
  have prefixEq : (xs.take i).toList = xs.toList.take i := Array.toList_extract
  rw [suffix, prefixEq]
  simp

#print axioms emptySuffix
