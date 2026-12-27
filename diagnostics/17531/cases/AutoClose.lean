set_option linter.unusedVariables false

-- Ordinary rw closes the reflexive goal. rw? applies a local rewrite
-- without that final attempt at rfl.
example {α : Type} (P : α → Prop) (a b : α) (e : a = b) (h : P a) : a = a := by
  rw? at h
  guard_hyp h : P b
  rfl

example {α : Type} (P : α → Prop) (a b : α) (e : a = b) (h : P a) : a = a := by
  rw [e] at h

-- The sibling goal still has the original h.
example {α : Type} (P : α → Prop) (a b : α) (e : a = b) (h : P a) : a = a ∧ P a := by
  constructor
  rw? at h
  guard_hyp h : P b
  rfl
  guard_hyp h : P a
  exact h

example {α : Type} (P : α → Prop) (a b : α) (e : a = b) (h : P a) : a = a ∧ P a := by
  constructor
  rw [e] at h
  guard_hyp h : P a
  exact h
