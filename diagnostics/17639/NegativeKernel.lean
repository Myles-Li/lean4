/- SPDX-License-Identifier: MIT -/
import Lean
open Lean Meta

structure Two where
  code : Nat
  other : Nat
def out (n : Nat) : Two := ⟨n, 7⟩

-- A well-typed goal and proof whose types do not match. Surface errors may
-- otherwise be rejected during elaboration, before addDeclCore runs.
run_meta do
  let a := mkApp (mkConst ``out) (mkRawNatLit 8)
  let b := mkApp (mkConst ``out) (mkRawNatLit 7)
  let lhs := mkProj ``Two 0 a
  let which ← IO.getEnv "FIELD_CASE"
  let rhs := match which with
    | some "index" => mkProj ``Two 1 a
    | some "value" => mkProj ``Two 0 (mkMData {} b)
    | _ => mkProj ``Two 0 (mkMData {} a)
  let goal ← mkEq lhs rhs
  let proof ← mkEqRefl lhs
  let env ← getEnv
  let .ok _ := Kernel.check env {} goal | throwError "ill-typed goal"
  let .ok _ := Kernel.check env {} proof | throwError "ill-typed proof"
  let decl := Declaration.thmDecl { name := `fieldCheck, levelParams := [], type := goal, value := proof }
  let depth := maxRecDepth.get (← getOptions)
  match env.toKernelEnv.addDeclCore 2000000 depth.toUSize decl none with
  | .ok _ => IO.println "kernel accepted"
  | .error e => throwKernelException e
