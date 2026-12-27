-- SPDX-License-Identifier: MIT
-- Adversarial example. The explicit rewrite points toward Array.
theorem window {xs : Array Nat} {i : Nat} :
    (xs.toList.drop i).take i = ((xs.drop i).take i).toList := by
  have h : (xs.drop i).toList = xs.toList.drop i := by
    rw [Array.drop_eq_extract, Array.toList_extract]
    exact List.drop_eq_extract.symm
  rw [Array.take_eq_extract, Array.toList_extract, h]
  simp

example (xs : Array Nat) (i : Nat) :
    (xs.toList.drop i).take i = ((xs.drop i).take i).toList := by
  simp [window]
