/-!
Two structural recursion groups over the same family.
In the first group each function visits a different type.
In the second both functions visit Rows and use different result types.
-/

namespace MutualIH

mutual
  inductive Tree : Type where
    | node : Rows n → Tree
  inductive Rows : Nat → Type where
    | nil : Rows 0
    | cons : Tree → Rows n → Rows (n + 1)
end

mutual
  def Rows.copy : Rows n → Rows n
    | .nil => .nil
    | .cons t ts => .cons t.copy ts.copy

  def Tree.copy : Tree → Tree
    | .node ts => .node ts.copy
end

mutual
  def Rows.count : Rows n → Nat
    | .nil => 0
    | .cons _ ts => ts.fill.length + 1

  def Rows.fill : Rows n → List Tree
    | .nil => []
    | .cons t ts => List.replicate (ts.count + 1) t
end

-- The order of constructor cases depends on the order of the inductive types.
-- The cons case needs the two induction hypotheses at different types.
theorem copy_id :
    (∀ {n} (xs : Rows n), xs.copy = xs) ∧ ∀ t : Tree, t.copy = t := by
  apply Rows.copy.mutual_induct
    (fun {_} xs => xs.copy = xs) (fun t => t.copy = t)
  all_goals
    first
    | rfl
    | intro n t ts ht hts
      exact congr (congrArg (@Rows.cons n) ht) hts
    | intro n ts hts
      exact congrArg (@Tree.node n) hts

theorem copy_id_unfolding :
    (∀ {n} (xs : Rows n), xs.copy = xs) ∧ ∀ t : Tree, t.copy = t := by
  apply Rows.copy.mutual_induct_unfolding
    (fun {_} xs r => r = xs) (fun t r => r = t)
  all_goals
    first
    | rfl
    | intro n t ts ht hts
      exact congr (congrArg (@Rows.cons n) ht) hts
    | intro n ts hts
      exact congrArg (@Tree.node n) hts

-- Each step needs the other function's induction hypothesis.
theorem count_fill :
    (∀ {n} (xs : Rows n), xs.count = n) ∧ ∀ {n} (xs : Rows n), xs.fill.length = n := by
  apply Rows.count.mutual_induct
    (fun {n} xs => xs.count = n) (fun {n} xs => xs.fill.length = n)
  · rfl
  · intro n t ts h
    exact congrArg Nat.succ h
  · rfl
  · intro n t ts h
    exact List.length_replicate.trans (congrArg Nat.succ h)

theorem count_fill_unfolding :
    (∀ {n} (xs : Rows n), xs.count = n) ∧ ∀ {n} (xs : Rows n), xs.fill.length = n := by
  apply Rows.count.mutual_induct_unfolding
    (fun {n} _ r => r = n) (fun {n} _ r => r.length = n)
  · rfl
  · intro n t ts h
    exact congrArg Nat.succ h
  · rfl
  · intro n t ts h
    exact List.length_replicate.trans (congrArg Nat.succ h)

end MutualIH
