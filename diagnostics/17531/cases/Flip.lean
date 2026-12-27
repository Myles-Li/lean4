example (P Q : Prop) (e : P = Q) (h : P) : Q ∧ Q := by
  rw? at h
  guard_hyp h : Q
  exact ⟨h, h⟩

example (P Q : Prop) (e : P = Q) (h : P) : Q := by
  rw? at h
  guard_hyp h : Q
  exact h
