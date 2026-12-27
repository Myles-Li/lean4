-- SPDX-License-Identifier: MIT
-- Keep the imports minimal. See TryBoth.lean for a proof of the premise.
module
prelude
import Init.Data.Array.Lemmas

example (xs : Array Nat) : (xs.extract xs.size xs.size).toList = [] := by simp

example (xs : Array Nat)
    (d : ∀ (a : Array Nat) (i : Nat), (a.drop i).toList = a.toList.drop i) :
    (xs.extract xs.size xs.size).toList = [] := by simp [↓ d]

example (xs : Array Nat)
    (d : ∀ (a : Array Nat) (i : Nat), (a.drop i).toList = a.toList.drop i) :
    (xs.extract xs.size xs.size).toList = [] := by simp [↓ d, List.drop_eq_nil_of_le]
