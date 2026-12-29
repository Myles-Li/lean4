/- SPDX-License-Identifier: MIT -/
import Lean
open Lean Meta

structure Trio (α : Type u) where
  middle : α
  last : α
  first : α
  f : α → α
  flag : Bool
def permute {α : Type u} (a b c : α) : Trio α := ⟨b, c, a, fun _ => a, true⟩
def swapEnds {α : Type u} (a b c : α) : Trio α := ⟨b, a, c, fun _ => c, false⟩

-- Same name, different universe instance. The first field is a closed
-- expression with a universe parameter. It must not be reused across levels.
structure TypeView (α : Type u) where
  carrier : Type u
  key : Nat
def view.{u} (n : Nat) : TypeView (ULift.{u} Unit) := ⟨ULift.{u} Unit, n⟩

def asNat (s : Bool) := if s then mkRawNatLit 3 else mkRawNatLit 9

def forms (T x : Expr) : Array Expr :=
  #[x, mkMData {} x, mkLet `z T x (mkBVar 0),
    mkApp (mkLambda `z .default T (mkBVar 0)) x]

run_meta do
  let env ← getEnv
  let tag := mkConst ``Nat
  let T := mkApp (mkConst ``Trio [0]) tag
  let mut yes := 0
  let mut no := 0
  let mut cases := #[]
  for p in [true,false] do
    for a in [false,true] do
      for b in [false,true] do
        for c in [false,true] do
          let f := if p then ``permute else ``swapEnds
          let arg := mkApp4 (mkConst f [0]) tag (asNat a) (asNat b) (asNat c)
          let vals := if p then #[b,c,a,a,p] else #[b,a,c,c,p]
          cases := cases.push (forms T arg, vals)
  for (ls,lv) in cases do
    for (rs,rv) in cases do
      for idx in [:5] do
        for j in [:4] do
          let lhs := mkProj ``Trio idx ls[j]!
          let rhs := mkProj ``Trio idx rs[(3*j+idx)%4]!
          let .ok _ := Kernel.check env {} lhs | throwError "bad left projection"
          let .ok _ := Kernel.check env {} rhs | throwError "bad right projection"
          let .ok eq := Kernel.isDefEq env {} lhs rhs | throwError "kernel exception"
          unless eq == (lv[idx]! == rv[idx]!) do throwError "mismatch at {idx} {j}"
          if eq then yes := yes+1 else no := no+1
  IO.println s!"checked {yes} equal and {no} unequal"
  for u in [Level.zero, Level.one] do
    for v in [Level.zero, Level.one] do
      let x := mkProj ``TypeView 0 (mkApp (mkConst ``view [u]) (mkRawNatLit 1))
      let y := mkProj ``TypeView 0 (mkApp (mkConst ``view [v]) (mkRawNatLit 2))
      let .ok _ := Kernel.check env {} x | throwError "bad lhs"
      let .ok _ := Kernel.check env {} y | throwError "bad rhs"
      let .ok ok := Kernel.isDefEq env {} x y | throwError "universe comparison failed"
      unless ok == (u == v) do throwError "unexpected universe comparison result"
      IO.println s!"carrier {u} {v} {ok}"
