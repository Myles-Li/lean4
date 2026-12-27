/--
info: Try this:
  [apply] rw [e] at h
  -- P b
-/
#guard_msgs in
example {α : Type} (P : α → Prop) (a b : α) (e : a = b) (h : P a) : ∃ x, P x := by
  rw? at h
  guard_hyp h : P b
  exact ⟨b, h⟩

def box {α : Type} (a : α) := a

theorem rule_1 {α : Type} (a : α) : box a = a := rfl

/--
info: Try this:
  [apply] (expose_names; rw [rule_1] at h)
  -- P b
---
info: Try this:
  [apply] rw [_root_.rule_1] at h
  -- P a
-/
#guard_msgs in
example {α : Type} (P : α → Prop) (a b : α)
    (rule : box a = b) (rule : P b → P b) (h : P (box a)) : P b := by
  rw? at h
  exact rule h

/--
info: Try this:
  [apply] rw [e] at h
  -- P y
-/
#guard_msgs in
example {α : Type} (P : α → Type) (x : α) (h : P x)
    (Q : P x → Prop) (k : Q h) (y : α) (e : x = y) : ∃ _ : P y, ∃ z, Q z := by
  rw? at h
  guard_hyp h : P y
  exact ⟨h, _, k⟩
