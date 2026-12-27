-- Intentional type error. The left zero is significant.
example (P : Prop) (a b : Nat) (h : P ∧ 0 + a = b) : a = b := by
  exact h.2
