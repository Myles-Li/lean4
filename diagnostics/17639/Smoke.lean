/- SPDX-License-Identifier: MIT -/
structure Ticket where
  audit : List Bool
  code : Nat
  flag : Bool

def emit (n : Nat) : Ticket := ⟨List.replicate n true, 7, false⟩
def pack (l : List Bool) : Ticket := ⟨l, 7, false⟩
def cache (n : Nat) := (emit n, true)
def width (n : Nat) := ((fun k : Nat => k + 1), emit n)

theorem direct : (emit 129).code = (emit 128).code := rfl
theorem localVal : (emit 129).code = (emit 128).code :=
  let q := emit 128
  show (emit 129).code = q.code from rfl
theorem redex : (emit 129).code = ((fun x : Ticket => x) (emit 128)).code := rfl
theorem via : (emit 129).code = ((fun x : Ticket => x) (emit 128)).code :=
  Eq.trans (show (emit 129).code = 7 from rfl) (show 7 = ((fun x : Ticket => x) (emit 128)).code from rfl)
theorem branch : (cache 17).1.code = (cache 16).1.code := rfl
theorem applyWidth (x : Nat) : (width 33).1 x = (width 32).1 x := rfl
theorem projEta (r : Ticket) : (Ticket.mk r.audit r.code r.flag).code = r.code := rfl
theorem agree (n m : Nat) : (pack (List.replicate n true)).code =
    (pack (List.replicate m false)).code := rfl
structure Packet (α : Type) where
  payload : α
  size : Nat
  pick : Fin (size + 1)
  yes : pick.val < size + 1
def send {α} (a : α) (n : Nat) : Packet α := ⟨a, n, ⟨0, Nat.zero_lt_succ _⟩, Nat.zero_lt_succ _⟩
theorem dep (n : Nat) : (send true n).pick = (send false n).pick := rfl
theorem proofField (n : Nat) : (send true n).yes = (send false n).yes := rfl
theorem stringBytes : "a".toByteArray = "a".toByteArray := rfl
theorem literal : (ByteArray.mk #[1, 2]).data = #[1, 2] := rfl
theorem generic {α β : Type} (x : α) (y z : β) : (x, y).1 = (x, z).1 := rfl
theorem subsequent (t : Ticket) : t.code = t.code := by
  trace_state
  rfl
#check redex
#check via
#check dep
#print axioms localVal
#print axioms redex
#print axioms via
#print axioms proofField
#print axioms agree
