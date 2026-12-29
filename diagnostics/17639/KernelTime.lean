/- SPDX-License-Identifier: MIT -/
import Lean
open Lean Meta

structure Entry where
  history : List Bool
  code : Nat
  flag : Bool
def make (n : Nat) : Entry := ⟨List.replicate n true, 7, true⟩
def save (xs : List Bool) : Entry := ⟨xs, 7, true⟩
def bits (n : Nat) := List.replicate n true
noncomputable def repeatEntry (n : Nat) : Entry :=
  Nat.rec (motive := fun _ => Entry) ⟨[], 7, true⟩ (fun _ p => p) n

-- A new kernel checker on each call. Inputs, context and field accessors
-- are built before timing. The loop and the success test are included.
def timed (tag : String) (a b : Expr) (count : Nat) : MetaM Unit := do
  let env ← getEnv
  let ctx ← getLCtx
  let lhs := mkApp (mkConst ``Entry.code) a
  let rhs := mkApp (mkConst ``Entry.code) b
  unless (Kernel.check env ctx lhs).isOk && (Kernel.check env ctx rhs).isOk do
    throwError "invalid field"
  let .ok true := Kernel.isDefEq env ctx lhs rhs | throwError "warmup"
  let t ← IO.monoNanosNow
  for _ in [:count] do
    match Kernel.isDefEq env ctx lhs rhs with
    | .ok true => pure ()
    | _ => throwError "unexpected result at {tag}"
  let u ← IO.monoNanosNow
  IO.println s!"{tag},{count},{u-t}"

run_meta do
  let i := mkRawNatLit 129
  let j := mkRawNatLit 128
  let k := mkApp2 (mkConst ``Nat.add) j (mkRawNatLit 0)
  let f := mkApp (mkConst ``make)
  let g := mkApp (mkConst ``repeatEntry)
  let h (n : Expr) := mkApp (mkConst ``save) (mkApp (mkConst ``bits) n)
  let a := f i
  let b := f j
  let T := mkConst ``Entry
  withLetDecl `p T b fun p => do
    timed "same" a a 3000
    timed "direct" a b 3000
    timed "spin" (g j) (g k) 3000
    timed "local" a p 16
    timed "mdata" a (mkMData {} b) 16
    timed "arg" (h i) (h j) 32
