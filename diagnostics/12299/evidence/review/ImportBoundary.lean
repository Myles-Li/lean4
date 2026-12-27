-- SPDX-License-Identifier: MIT
module
prelude
import Init.Data.Array.Lemmas

variable {α : Type u} (xs : Array α) (n : Nat)

example : (xs.extract xs.size xs.size).toList = [] := by simp
example : (xs.extract (xs.size + n) xs.size).toList = [] := by simp
example : (xs.drop (xs.size + n)).toList = [] := by simp
example : (xs.toList.drop (xs.size + n)).take (xs.size - (xs.size + n)) = [] := by simp
