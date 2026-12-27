import Mathlib.Order.Bounds.Basic
import Mathlib.Basic.Real.Basic

-- Adapted from pbevin's example in leanprover/lean4#17531.
example (A : Set ℝ) (b : ℝ) (h : b ∈ upperBounds A) : ∀ y ∈ A, y ≤ b := by
  rw? at h
  exact h

-- Change only the instance argument of the target relation.
example (A : Set ℝ) (b : ℝ) (h : b ∈ upperBounds A) :
    ∀ y ∈ A, @LE.le ℝ (@Preorder.toLE ℝ Real.instPreorder) y b := by
  rw? at h
  exact h

set_option pp.all true in
example (A : Set ℝ) (b : ℝ) (h : b ∈ upperBounds A) : ∀ y ∈ A, y ≤ b := by
  rw [mem_upperBounds] at h
  trace_state
  guard_target =ₛ ∀ y ∈ A, @LE.le ℝ Real.instLE y b
  guard_hyp h :ₛ ∀ x ∈ A, @LE.le ℝ (@Preorder.toLE ℝ Real.instPreorder) x b
  fail_if_success guard_hyp h :ₛ ∀ x ∈ A, x ≤ b
  guard_hyp h :~ ∀ x ∈ A, x ≤ b
  exact h
