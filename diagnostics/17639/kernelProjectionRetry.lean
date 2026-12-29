/- SPDX-License-Identifier: MIT -/
-- Proposed regression test for tests/elab. The stock versions in this study
-- intentionally fail the allocation check. No change to default limits.
import Lean
open Lean Meta

structure AuditRow where
  log : List Bool
  code : Nat
  valid : Bool

def audited (n : Nat) : AuditRow := ⟨List.replicate n true, 7, true⟩
def indexed (n : Nat) : AuditRow := ⟨[], n, false⟩

example : (audited 65).code = (audited 64).code :=
  let p := audited 64
  show (audited 65).code = p.code from rfl

run_meta do
  let a := mkApp (mkConst ``audited) (mkRawNatLit 65)
  let b := mkApp (mkConst ``audited) (mkRawNatLit 64)
  let env ← getEnv
  let T := mkConst ``AuditRow
  let code := mkProj ``AuditRow 1
  let read := mkApp (mkConst ``AuditRow.code)
  let beta := mkApp (mkLambda `z .default T (mkBVar 0))
  withLetDecl `x T a fun x => withLetDecl `y T b fun y => do
    let ctx ← getLCtx
    let mut over : Nat := 0
    for (l,r) in [(a,b), (a,y), (x,y), (mkMData {} a,beta b)] do
      for sel in [read,code] do
        let lhs := sel l
        let rhs := sel r
        let .ok _ := Kernel.check env ctx lhs | throwError "invalid lhs"
        let .ok _ := Kernel.check env ctx rhs | throwError "invalid rhs"
        let start ← IO.getNumHeartbeats
        let .ok true := Kernel.isDefEq env ctx lhs rhs | throwError "unexpected inequality"
        if (← IO.getNumHeartbeats) - start > 5000 then over := over + 1
    let term := fun n => code (mkApp (mkConst ``indexed) (mkRawNatLit n))
    let .ok false := Kernel.isDefEq env ctx (term 8) (term 7) | throwError "unexpected equality"
    unless over == 0 do throwError "expensive projected comparisons: {over}/8"
