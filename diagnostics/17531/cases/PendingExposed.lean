def box {α : Type} (a : α) := a

theorem rule_1 {α : Type} (a : α) (_ : False) : box a = a := rfl

example {α : Type} (P : α → Prop) (a : α)
    (rule : box a = a) (rule : P a → P a) (h : P (box a)) : ∃ x, P x := by
  (expose_names; rw [rule_1] at h)
  exact ⟨a, rule h⟩
