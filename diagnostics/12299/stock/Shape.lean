-- SPDX-License-Identifier: MIT
-- An opaque predicate leaves no second side of an equality to rewrite.
set_option trace.Meta.Tactic.simp.rewrite true in
example {α : Type u} (as : Array α) (n : Nat) (P : List α → Prop)
    (h : P (as.drop n).toList) : P (List.drop n as.toList) := by
  simp at h
  guard_hyp h :ₛ P (List.drop n as.toList)
  exact h
