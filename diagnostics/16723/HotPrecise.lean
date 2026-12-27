-- SPDX-License-Identifier: MIT
-- Run the same instance-driven loop directly and through a projected input type.
class Feed (α : Type) where
  Input : Type
  read : Input → α

instance : Feed UInt64 := ⟨UInt64, id⟩

class Step where
  advance : UInt64 → UInt64

@[inline, instance_reducible] def byOffset (k : UInt64) : Step := ⟨fun x => x * 1664525 + k⟩

@[noinline] def spin [op : Step] : Nat → UInt64 → UInt64
  | 0, x => x
  | n + 1, x => spin n (op.advance x)

@[noinline] def pipeline {α : Type} [Feed α] (selectStep : α → Step)
    (k : Feed.Input α) (n : Nat) (x : UInt64) : UInt64 :=
  @spin (selectStep (Feed.read k)) n x

@[noinline, specialize] def straight (selectStep : UInt64 → Step)
    (k : UInt64) (x : UInt64) : UInt64 :=
  @spin (selectStep k) 2 x

@[noinline] def runHot (k : UInt64) (n : Nat) (x : UInt64) : UInt64 × UInt64 :=
  let a := @straight byOffset k x
  let b := @pipeline UInt64 _ byOffset k n x
  (a, b)

def main (args : List String) : IO Unit := do
  let n := ((args[0]?).bind String.toNat?).getD 17
  let k := ((args[1]?).bind String.toNat?).getD 19
  let x := ((args[2]?).bind String.toNat?).getD 23
  let (a, b) := runHot k.toUInt64 n x.toUInt64
  IO.println s!"{a} {b}"
