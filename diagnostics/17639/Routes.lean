/- SPDX-License-Identifier: MIT -/
import Lean
open Lean Meta

structure Ledger where
  log : List Bool
  code : Nat
  ok : Bool

def made (n : Nat) : Ledger := ⟨List.replicate n true, 7, true⟩
def takeLog (xs : List Bool) : Ledger := ⟨xs, 7, true⟩
abbrev takeAbbrev (xs : List Bool) : Ledger := ⟨xs, 7, true⟩
def dropLog (_xs : List Bool) : Ledger := ⟨[], 7, true⟩
def bundle (n : Nat) := (made n, true)
def sameKey (key : Nat) (xs : List Bool) : Ledger := ⟨xs, key, true⟩
def keyFn (n : Nat) : Ledger := ⟨List.replicate n true, n, true⟩
def aliasMade (n : Nat) := made n
def pairOf (n : Nat) := (0, List.replicate n true)
def bits (n : Nat) := List.replicate n true

-- Congruence can be far cheaper than computing even the first constructor.
noncomputable def spin (n : Nat) : Ledger :=
  Nat.rec (motive := fun _ => Ledger) ⟨[], 7, false⟩ (fun _ p => p) n
noncomputable def delayed : Ledger := spin 128
noncomputable def slowField (n : Nat) : Ledger :=
  ⟨[], (spin n).code, true⟩
noncomputable def delayedPair : Nat × Bool := ((spin 128).code, false)
noncomputable def pairSpin (n : Nat) : Nat × Bool :=
  Nat.rec (motive := fun _ => Nat × Bool) (7, false) (fun _ p => p) n
noncomputable def delayedProd : Nat × Bool := pairSpin 128

structure Slot (α : Type) where
  log : List Bool
  key : Nat
  value : Fin (key + 1)
  extra : α
def dep (n : Nat) (b : Bool) : Slot Bool :=
  ⟨List.replicate n b, 3, if b then 1 else 2, b⟩
def depSame (n : Nat) : Slot Bool := ⟨List.replicate n true, 3, 2, false⟩
def fn (n : Nat) := ((fun x : Nat => x + 1), List.replicate n true)
def mkEta (r : Ledger) : Ledger := ⟨r.log, r.code, r.ok⟩
def bet (ty e : Expr) := mkApp (mkLambda .anonymous .default ty (mkBVar 0)) e
def md (e : Expr) := mkMData KVMap.empty e

def compareOne (label : String) (a b : Expr) (expected := true) : MetaM Unit := do
  let env ← getEnv
  let ctx ← getLCtx
  unless (Kernel.check env ctx a).isOk && (Kernel.check env ctx b).isOk do
    throwError "ill-typed input {label}"
  let t ← IO.getNumHeartbeats
  let r := Kernel.isDefEq env ctx a b
  let u ← IO.getNumHeartbeats
  match r with
  | .ok eq =>
    unless eq == expected do throwError "unexpected result {label}"
    IO.println s!"{label},{eq},{u-t}"
  | .error e => throwKernelException e

run_meta do
  let T := mkConst ``Ledger
  let read := mkProj ``Ledger 1
  let nat := mkRawNatLit
  let tr := mkConst ``Bool.true
  let fa := mkConst ``Bool.false
  let mk (f : Name) := mkApp (mkConst f)
  for n in [8, 32, 128] do
    let cmp (tag : String) (a b : Expr) (ok := true) :=
      compareOne s!"{n},{tag}" a b ok
    let i := nat (n+1)
    let j := nat n
    let k := mkApp2 (mkConst ``Nat.add) j (nat 0)
    let a := mk ``made i
    let b := mk ``made j
    let xs := mk ``bits i
    let ys := mk ``bits j
    withLetDecl `x T a fun x => withLetDecl `y T b fun y => do
      for (s, l, r) in [("direct",a,b), ("oneLet",a,y), ("twoLet",x,y),
          ("left",x,b), ("oneTag",a,md b), ("twoTag",md a,md b),
          ("twoBeta",bet T a,bet T b), ("mixed",md a,bet T b),
          ("inline",a,mkLet .anonymous T b (mkBVar 0)),
          ("sameObj",x,x), ("sameVal",a,bet T a), ("alias",mk ``aliasMade i,md b),
          ("join",mk ``made k,b)] do
        cmp s (read l) (read r)
    for (f,name) in [(``takeLog,"arg"), (``takeAbbrev,"abbrev"), (``dropLog,"discard")] do
      let l := mk f xs
      let r := mk f ys
      cmp name (read l) (read r)
      cmp (name ++ "Tag") (read l) (read (md r))
      cmp (name ++ "Both") (read (md l)) (read (bet T r))
    cmp "keyArg" (read (mkApp2 (mkConst ``sameKey) j xs)) (read (mkApp2 (mkConst ``sameKey) j ys))
    cmp "otherField" (mkProj ``Ledger 0 a) (mkProj ``Ledger 0 (md b)) false
    cmp "wrong" (read (mk ``keyFn i)) (read (md (mk ``keyFn j))) false
    cmp "dependent" (mkProj ``Slot 2 (mk ``depSame i)) (mkProj ``Slot 2 (md (mk ``depSame j)))
    cmp "dependentWrong" (mkProj ``Slot 2 (mkApp (mk ``dep i) tr)) (mkProj ``Slot 2 (md (mkApp (mk ``dep j) fa))) false
    let fst := mkProj ``Prod 0
    cmp "nested" (read (fst (mk ``bundle i))) (read (fst (mk ``bundle j)))
    cmp "nestedWrap" (read (md (fst (mk ``bundle i)))) (read (bet T (fst (mk ``bundle j))))
    cmp "applied" (mkApp (fst (mk ``fn i)) j) (mkApp (fst (mk ``fn j)) j)
    cmp "appliedWrong" (mkApp (fst (mk ``fn i)) j) (mkApp (fst (mk ``fn j)) i) false
    withLetDecl `p (← inferType (mk ``pairOf j)) (mk ``pairOf j) fun p => do
      cmp "prodLet" (fst (mk ``pairOf i)) (fst p)
      cmp "prodTag" (fst (mk ``pairOf i)) (fst (md (mk ``pairOf j)))
    for (f,name) in [(``spin,"spin"), (``slowField,"slowField")] do
      let l := mk f j
      let r := mk f k
      cmp name (read l) (read r)
      cmp (name ++ "Both") (read (md l)) (read (bet T r))
    withLocalDeclD `q T fun q => do
      cmp "eta" (read (mk ``mkEta q)) (read q)
      withLocalDeclD `r T fun r => cmp "neutral" (read q) (read r) false
  let d := mkConst ``delayed
  compareOne "0,constant" (read (md d)) (read (bet T d))
  let e := mkConst ``delayedProd
  let U ← inferType e
  withLetDecl `p U e fun p => withLetDecl `q U e fun q => do
    compareOne "0,prodTwin" (mkProj ``Prod 0 p) (mkProj ``Prod 0 q)
