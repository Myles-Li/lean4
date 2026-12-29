/- SPDX-License-Identifier: MIT -/
import Lean
open Lean Meta
structure Box where
  history : List Nat
  code : Nat

-- The constructor body contains many explicit occurrences of one parameter.
-- Exact length is fixed at definition time. No recursive evaluation is needed.
run_meta do
  let nat := mkConst ``Nat
  let cons := mkApp (mkConst ``List.cons [0]) nat
  let nil := mkApp (mkConst ``List.nil [0]) nat
  for size in [2, 8, 32, 96] do
    let name := (`bodyBox).appendIndexAfter size
    let mut xs := nil
    for _ in [:size] do xs := mkApp2 cons (mkBVar 0) xs
    let val := mkApp2 (mkConst ``Box.mk) xs (mkRawNatLit 7)
    addDecl <| .defnDecl {
      name, levelParams := [], type := mkForall `n .default nat (mkConst ``Box)
      value := mkLambda `n .default nat val, hints := .regular 1, safety := .safe
    }
    let i := mkRawNatLit 3
    let j := mkApp2 (mkConst ``Nat.add) i (mkRawNatLit 0)
    let l := mkApp (mkConst name) i
    let r := mkApp (mkConst name) j
    let env' ← getEnv
    for (tag,a,b) in [("bare",l,r), ("both",mkMData {} l,mkMData {} r)] do
      let x := mkProj ``Box 1 a
      let y := mkProj ``Box 1 b
      let .ok _ := Kernel.check env' {} x | throwError "bad lhs"
      let .ok _ := Kernel.check env' {} y | throwError "bad rhs"
      let h ← IO.getNumHeartbeats
      let .ok true := Kernel.isDefEq env' {} x y | throwError "unexpected comparison"
      let stop ← IO.getNumHeartbeats
      IO.println s!"{size},{tag},{stop-h}"
