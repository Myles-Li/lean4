/--
info: Try this:
  [apply] rw [e] at h
  -- Q
-/
#guard_msgs in
example (P Q : Prop) (e : P = Q) (h : P) : Q ∧ Q := by
  rw? at h
  guard_hyp h : Q
  exact ⟨h, h⟩
