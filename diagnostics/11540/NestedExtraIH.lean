/-! Nested vectors and lists, with a varying accumulator before the decreasing argument. -/
namespace NestedExtra

inductive V (α : Type u) : Nat → Type u where
  | nil : V α 0
  | cons : α → V α n → V α (n + 1)

inductive T (α : Type u) where
  | leaf : α → T α
  | many : List (T α) → T α
  | node : V (T α) n → T α

variable {α : Type u}

mutual
  def cpV (k : Nat) : V (T α) n → V (T α) n
    | .nil => .nil
    | .cons t ts => .cons (cpT (k + 1) t) (cpV (k + 2) ts)
  termination_by structural ts => ts

  def cpL (k : Nat) : List (T α) → List (T α)
    | [] => []
    | t :: ts => cpT (k + 1) t :: cpL (k + 2) ts
  termination_by structural ts => ts

  def cpT (k : Nat) : T α → T α
    | .leaf a => .leaf a
    | .many ts => .many (cpL (k + 1) ts)
    | .node ts => .node (cpV (k + 2) ts)
  termination_by structural t => t
end

#print cpV

def CopyIdentity (α : Type u) : Prop :=
  (∀ {n : Nat} (k : Nat) (ts : V (T α) n), cpV k ts = ts) ∧
  (∀ (k : Nat) (t : T α), cpT k t = t) ∧
  (∀ (k : Nat) (ts : List (T α)), cpL k ts = ts)

theorem copy_id : CopyIdentity α := by
  apply cpV.mutual_induct
    (fun {_} k ts => cpV k ts = ts)
    (fun k t => cpT k t = t)
    (fun k ts => cpL k ts = ts)
  · intro k a; rfl
  · intro k ts ih; exact congrArg T.many ih
  · intro k n ts ih; exact congrArg T.node ih
  · intro k; rfl
  · intro k t ts ht hts
    have h := congr (congrArg List.cons ht) hts
    exact h
  · intro k; rfl
  · intro k n t ts ht hts; exact congr (congrArg V.cons ht) hts

theorem copy_id_unfolding : CopyIdentity α := by
  apply cpV.mutual_induct_unfolding
    (fun {_} _ ts r => r = ts)
    (fun _ t r => r = t)
    (fun _ ts r => r = ts)
  · intro k a; rfl
  · intro k ts ih; exact congrArg T.many ih
  · intro k n ts ih; exact congrArg T.node ih
  · intro k; rfl
  · intro k t ts ht hts
    have h := congr (congrArg List.cons ht) hts
    exact h
  · intro k; rfl
  · intro k n t ts ht hts; exact congr (congrArg V.cons ht) hts

#print axioms copy_id
#print axioms copy_id_unfolding

end NestedExtra
