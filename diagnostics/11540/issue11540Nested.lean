/-!
The auxiliary function comes first. Its List argument has fewer indices than T.
-/
inductive T : Nat → Type where
  | leaf : T 0
  | node : List (T 0) → T n

mutual
  def copyList : List (T 0) → List (T 0)
    | [] => []
    | t :: ts => copyTree t :: copyList ts
  termination_by structural ts => ts

  def copyTree : T n → T n
    | .leaf => .leaf
    | .node ts => .node (copyList ts)
  termination_by structural t => t
end

theorem copy_id : (∀ ts, copyList ts = ts) ∧ ∀ {n} (t : T n), copyTree t = t := by
  apply copyList.mutual_induct (fun ts => copyList ts = ts) (fun {_} t => copyTree t = t)
  · rfl
  · intro n ts h
    exact congrArg (@T.node n) h
  · rfl
  · intro t ts ht hts
    have h := congr (congrArg List.cons ht) hts
    exact h
