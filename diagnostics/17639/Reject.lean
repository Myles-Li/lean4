/- SPDX-License-Identifier: MIT -/
structure Ticket where
  code : Nat
  alt : Nat

def make (n : Nat) : Ticket := ⟨n, 7⟩
theorem differentCode : (make 8).code = ((fun r : Ticket => r) (make 7)).code := rfl
theorem differentIndex : (make 8).code = (make 8).alt := rfl
theorem badParam : (true, 7).1 = (false, 7).1 := rfl
theorem differentLocal : (make 7).code = (make 8).code :=
  let x := make 8
  show (make 7).code = x.code from rfl
theorem badProof (n : Nat) (h : n = 7) : n = 8 := by
  trace_state
  exact h
structure D where
  n : Nat
  pos : Fin (n+1)
def d (n : Nat) : D := ⟨n, ⟨0, Nat.zero_lt_succ _⟩⟩
def badType : Fin 4 := (d 4).pos
theorem continues (x : Nat) : (make x).code = x := rfl
#print axioms continues
