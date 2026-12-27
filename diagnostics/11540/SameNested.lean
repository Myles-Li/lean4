inductive T where
  | leaf
  | node : List T → T

mutual
def sizes : List T → Nat
  | .nil => 0
  | .cons t ts => sizeT t + sizes ts
termination_by structural ts => ts

def sizeT : T → Nat
  | .leaf => 1
  | .node ts => sizes ts + 1
termination_by structural t => t
end

