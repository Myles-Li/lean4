example {α : Type} (P Q : α → Prop) (x : α) (e : P = fun y => Q y) (h : P x) : ∃ z, Q z := by
  rw? at h
  guard_hyp h :ₛ Q x
  exact ⟨x, h⟩

example {α : Type} (P Q : α → Prop) (x : α) (e : P = fun y => Q y ∧ True) (h : P x) : ∃ z, Q z := by
  rw? at h
  guard_hyp h :ₛ Q x ∧ True
  exact ⟨x, h.1⟩

example {α : Type} (P Q : α → Prop) (x : α) (e : P = fun y => Q y ∧ True) (h : P x) : ∃ z, Q z := by
  rw [e] at h
  guard_hyp h :ₛ Q x ∧ True
  exact ⟨x, h.1⟩
