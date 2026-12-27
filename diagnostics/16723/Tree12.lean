-- SPDX-License-Identifier: MIT
class Job where
  score : Nat → Nat

class Domain where
  item : Type
  weight : Nat

@[instance_reducible] def numbers : Domain := ⟨Nat, 0⟩

def runJob (j : Job) (s : Nat) : Nat := j.score s

@[noinline] def certain [d : Domain] (f : Nat → Job) (x s : Nat) :=
  runJob (f x) (s + d.weight)

@[noinline] def unknown [d : Domain] (f : d.item → Job) (x : d.item) (s : Nat) :=
  runJob (f x) (s + d.weight)

@[instance_reducible] def branch (f : Nat → Job) : Job :=
  ⟨fun s => if s % 2 == 1 then @unknown numbers f (s+3) (s+1) else @certain numbers f s (s+1)⟩

def tree (s : Nat) : Nat :=
  runJob (
    branch (fun x0 =>
    branch (fun x1 =>
    branch (fun x2 =>
    branch (fun x3 =>
    branch (fun x4 =>
    branch (fun x5 =>
    branch (fun x6 =>
    branch (fun x7 =>
    branch (fun x8 =>
    branch (fun x9 =>
    branch (fun x10 =>
    branch (fun x11 =>
    ⟨fun y => y + x0 + x1 + x2 + x3 + x4 + x5 + x6 + x7 + x8 + x9 + x10 + x11⟩))))))))))))) s
