inductive V (α : Type) : Nat → Type where
  | nil : V α 0
  | cons : α → V α n → V α (n+1)

inductive T where
  | leaf
  | node : V T n → T

mutual
def sizes : V T n → Nat
  | .nil => 0
  | .cons t ts => sizeT t + sizes ts
termination_by structural ts => ts

def sizeT : T → Nat
  | .leaf => 1
  | .node ts => sizes ts + 1
termination_by structural t => t
end

