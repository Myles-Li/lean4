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

#check Forest.width.induct
