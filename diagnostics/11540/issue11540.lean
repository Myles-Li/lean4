/-!
Functional induction on a non-leading member of a mutual inductive group (#11540).
The two types have different numbers of indices. Both principles must supply the tail IH.
-/

mutual
  inductive Tree where
    | node : Forest n → Tree
  inductive Forest : Nat → Type where
    | empty : Forest 0
    | add : Tree → Forest n → Forest (n + 1)
end

def Forest.width : Forest n → Nat
  | .empty => 0
  | .add _ ts => ts.width + 1

example (ts : Forest n) : ts.width = n := by
  fun_induction Forest.width
  · rfl
  · exact congrArg Nat.succ (by assumption)

set_option tactic.fun_induction.unfolding false in
example (ts : Forest n) : ts.width = n := by
  fun_induction Forest.width
  · rfl
  · exact congrArg Nat.succ (by assumption)
