mutual
  inductive Tree : Bool → Type where
    | node : Forest → Tree b
  inductive Forest where
    | empty
    | add : Tree b → Forest → Forest
end

def Forest.width : Forest → Nat
  | .empty => 0
  | .add _ ts => ts.width + 1

#check Forest.width.induct
