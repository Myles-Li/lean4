-- SPDX-License-Identifier: MIT
-- Diagnostic from the mixed-extract certificate. No local simp attributes.
import Init

namespace DropOverlap
variable {α : Type} (a : Array α) (i : Nat) (P : List α → Prop)

theorem direct : (a.drop i).toList = a.toList.drop i := by
  rw [Array.drop_eq_extract, Array.toList_extract, List.extract_eq_take_drop]
  apply List.take_of_length_le
  rw [List.length_drop, Array.length_toList]
  exact Nat.le_refl _

-- Both rules are deliberately listed, even if one is unused.
set_option linter.unusedSimpArgs false
set_option trace.Meta.Tactic.simp.rewrite true

theorem directAlone (h : P (a.drop i).toList) : P (a.toList.drop i) := by
  simp only [direct] at h
  exact h

theorem extractAlone (h : P (a.drop i).toList) : P (a.toList.extract i a.size) := by
  simp only [Array.toList_extract] at h
  exact h

theorem both (h : P (a.drop i).toList) : P (a.toList.extract i a.size) := by
  simp only [direct, Array.toList_extract] at h
  exact h

theorem swapped (h : P (a.drop i).toList) : P (a.toList.extract i a.size) := by
  simp only [Array.toList_extract, direct] at h
  exact h

theorem pre (h : P (a.drop i).toList) : P (a.toList.drop i) := by
  simp only [↓ direct, Array.toList_extract] at h
  exact h

theorem preSwapped (h : P (a.drop i).toList) : P (a.toList.drop i) := by
  simp only [Array.toList_extract, ↓ direct] at h
  exact h

#print axioms direct
#print axioms directAlone
#print axioms extractAlone
#print axioms both
#print axioms swapped
#print axioms pre
#print axioms preSwapped
end DropOverlap
