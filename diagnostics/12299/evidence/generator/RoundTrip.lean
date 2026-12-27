-- SPDX-License-Identifier: MIT
-- Reduced after observing losses in the held batch. Separate from that batch.
import Init
variable {α : Type} (a b : Array α) (i : Nat)

theorem roundTripDirect :
    ((a ++ b).drop i).toList.toArray = (a ++ b).drop i :=
  Array.toArray_toList

#print axioms roundTripDirect

example : ((a ++ b).drop i).toList.toArray = (a ++ b).drop i := by simp
example : ((a ++ b).take i).toList.toArray = (a ++ b).take i := by simp

#check Nat.succ
