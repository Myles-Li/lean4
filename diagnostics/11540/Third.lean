namespace Third

mutual
  inductive A : Type where
    | wrap : B false true → A
  inductive B : Bool → Bool → Type where
    | hold : C n → B false true
  inductive C : Nat → Type where
    | nil : C 0
    | cons : A → C n → C (n + 1)
    | join : C n → C m → C (n + m)
end

def C.toList : C n → List A
  | .nil => []
  | .cons a xs => a :: xs.toList
  | .join xs ys => xs.toList ++ ys.toList

-- Both IHs are required in the join case, even for different indices.
theorem length_toList (xs : C n) : xs.toList.length = n := by
  fun_induction C.toList
  · rfl
  · rename_i ih
    exact congrArg Nat.succ ih
  · rename_i ih₁ ih₂
    exact List.length_append.trans (congr (congrArg Nat.add ih₁) ih₂)

set_option tactic.fun_induction.unfolding false in
theorem length_toList_plain (xs : C n) : xs.toList.length = n := by
  fun_induction C.toList
  · rfl
  · rename_i ih
    exact congrArg Nat.succ ih
  · rename_i ih₁ ih₂
    exact List.length_append.trans (congr (congrArg Nat.add ih₁) ih₂)

end Third
