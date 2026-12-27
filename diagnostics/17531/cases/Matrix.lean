example (P : Prop) (a b : Nat) (h : P ∧ 0 + a = b) : True := by
  rw? at h
  trivial

example (P : Prop) (a b : Nat) (h : P ∧ 0 + a = b) : P ∧ a = b := by
  rw? at h
  exact h

example (P : Prop) (a b : Nat) (h : P ∧ 0 + a = b) : a = b := by
  rw? at h
  exact h.2

example (P : Prop) (a b : Nat) (h : P ∧ 0 + a = b) : b = a := by
  rw? at h
  exact h.2.symm

example (P : Prop) (a b : Nat) (h : P ∧ 0 + a = b) : True := by
  rw [Nat.zero_add] at h
  trivial

example (P : Prop) (a b : Nat) (h : P ∧ 0 + a = b) : P ∧ a = b := by
  rw [Nat.zero_add] at h
  exact h

example (P : Prop) (a b : Nat) (h : P ∧ 0 + a = b) : a = b := by
  rw [Nat.zero_add] at h
  exact h.2

example (P : Prop) (a b : Nat) (h : P ∧ 0 + a = b) : b = a := by
  rw [Nat.zero_add] at h
  exact h.2.symm
