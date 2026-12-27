-- Core-only analogue of the order-class projection in lean4#17531.
-- Compare the displayed forms with the explicit instance arguments below.
class OrderView (α : Type) extends LE α

instance natOrderView : OrderView Nat where
  toLE := instLENat

def upper {α} [LE α] (S : α → Prop) (s : α) := ∀ x, S x → x ≤ s

theorem upper_iff {α} [OrderView α] {S : α → Prop} {s : α} :
    upper S s ↔ ∀ x, S x → x ≤ s := Iff.rfl

example (S : Nat → Prop) (s : Nat) (h : upper S s) : ∀ x, S x → x ≤ s := by
  rw? at h
  exact h

-- Change only the goal's dictionary to the one used by upper_iff.
example (S : Nat → Prop) (s : Nat) (h : upper S s) :
    ∀ x, S x → @LE.le Nat (@OrderView.toLE Nat natOrderView) x s := by
  rw? at h
  exact h

set_option pp.all true in
example (S : Nat → Prop) (s : Nat) (h : upper S s) : ∀ x, S x → x ≤ s := by
  rw [upper_iff] at h
  guard_target =ₛ ∀ x, S x → @LE.le Nat instLENat x s
  guard_hyp h :ₛ ∀ x, S x → @LE.le Nat (@OrderView.toLE Nat natOrderView) x s
  fail_if_success guard_hyp h :ₛ ∀ x, S x → x ≤ s
  guard_hyp h :~ ∀ x, S x → x ≤ s
  trace_state
  exact h
