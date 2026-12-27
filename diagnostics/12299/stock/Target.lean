-- SPDX-License-Identifier: MIT
-- Does the direct equality close? A successful proof of Issue.lean alone
-- cannot distinguish simplification of its left side from both sides changing.
example {α : Type u} (as : Array α) (n : Nat) :
    (Array.drop as n).toList = List.drop n as.toList := by
  simp
