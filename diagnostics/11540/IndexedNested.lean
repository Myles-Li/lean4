inductive T : Nat → Type where
  | leaf : T 0
  | node : List (T 0) → T n

mutual
def sizes : List (T 0) → Nat
  | .nil => 0
  | .cons t ts => sizeT t + sizes ts
termination_by structural ts => ts

def sizeT : T n → Nat
  | .leaf => 1
  | .node ts => sizes ts + 1
termination_by structural t => t
end

