def box {α : Type} (a : α) := a

theorem rule_1 {α : Type} (a : α) : box a = a := rfl

example {α : Type} (P : α → Prop) (a b : α)
    (rule : box a = b) (rule : P b → P b) (h : P (box a)) : P b := by
  (expose_names; rw [rule_1] at h)
  exact rule h
