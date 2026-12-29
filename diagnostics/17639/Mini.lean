/- SPDX-License-Identifier: MIT -/
import Lean.Elab.BuiltinEvalCommand
open Lean Meta

structure R where
  log : List Bool
  code : Nat
  flag : Bool

def bits (n : Nat) := List.replicate n true
def buildR (n : Nat) : R := ⟨List.replicate n true, 7, true⟩
def storeR (xs : List Bool) : R := ⟨xs, 7, true⟩

run_meta do
  let env ← getEnv
  let make n := mkApp (mkConst ``buildR) (mkRawNatLit n)
  let save n := mkApp (mkConst ``storeR) (mkApp (mkConst ``bits) (mkRawNatLit n))
  let read := mkProj ``R 1
  for (label,l,r) in [("bare",make 129,make 128),
      ("tag",make 129,mkMData {} (make 128)), ("args",save 129,save 128)] do
    let a := read l
    let b := read r
    let .ok _ := Kernel.check env {} a | throwError "invalid lhs"
    let .ok _ := Kernel.check env {} b | throwError "invalid rhs"
    let start ← IO.getNumHeartbeats
    let .ok true := Kernel.isDefEq env {} a b | throwError "unexpected result"
    let stop ← IO.getNumHeartbeats
    IO.println s!"{label}: {stop-start}"
