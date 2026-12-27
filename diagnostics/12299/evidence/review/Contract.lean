-- SPDX-License-Identifier: MIT
-- Independent acceptance test for the default simp set imported by Init.
import Init
set_option autoImplicit false
namespace Review12299
universe u

def Claim : Prop :=
  ∀ (α : Type u) (xs : Array α) (i j : Nat),
    (xs.drop i).toList = xs.toList.drop i ∧
    (xs.take i).toList = xs.toList.take i ∧
    ((xs.drop i).take j).toList = (xs.toList.drop i).take j ∧
    ((xs.take i).drop j).toList = (xs.toList.take i).drop j ∧
    (xs.drop i).toList = (xs.toList.drop i).take (xs.size - i)

theorem witness : Claim.{u} := by
  intro α xs i j
  exact ⟨by simp, by simp, by simp, by simp, by simp⟩

theorem restricted (α : Type u) (xs : Array α) (i j : Nat) (_ : i ≤ xs.size) :
    (xs.drop i).toList = xs.toList.drop i ∧
    (xs.take i).toList = xs.toList.take i ∧
    ((xs.drop i).take j).toList = (xs.toList.drop i).take j ∧
    ((xs.take i).drop j).toList = (xs.toList.take i).drop j ∧
    (xs.drop i).toList = (xs.toList.drop i).take (xs.size - i) :=
  witness α xs i j

theorem accepted : Claim.{u} := witness
#print axioms accepted
end Review12299
