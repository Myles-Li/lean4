/- SPDX-License-Identifier: MIT -/
import Lean
open Lean Meta

-- A small, independent model of retaining a component and extending its sibling.
def original (n : Nat) := (7, List.replicate n true)
def extend (n : Nat) (extra : List Bool) :=
  ((original n).1, (original n).2 ++ extra)
def installed (n : Nat) := extend n [false]

theorem retained (n : Nat) : (installed n).1 = (original n).1 :=
  let x := installed n
  let y := original n
  show x.1 = y.1 from rfl

theorem explicit (n : Nat) : (installed n).1 = (original n).1 :=
  Eq.trans (show (installed n).1 = 7 from rfl) (show 7 = (original n).1 from rfl)
#print axioms retained
#print axioms explicit

run_meta do
  let env ← getEnv
  for n in [8, 32, 128] do
    let left := mkApp (mkConst ``installed) (mkRawNatLit n)
    let right := mkApp (mkConst ``original) (mkRawNatLit n)
    let T ← inferType left
    withLetDecl `l T left fun l => withLetDecl `r T right fun r => do
      let ctx ← getLCtx
      for (tag,a,b) in [("bare",left,right),("both",l,r),("tag",mkMData KVMap.empty left,mkMData KVMap.empty right)] do
        let x ← mkAppM ``Prod.fst #[a]
        let y ← mkAppM ``Prod.fst #[b]
        let .ok _ := Kernel.check env ctx x | throwError "ill-typed lhs"
        let .ok _ := Kernel.check env ctx y | throwError "ill-typed rhs"
        let h ← IO.getNumHeartbeats
        let .ok true := Kernel.isDefEq env ctx x y | throwError "unexpected comparison"
        let stop ← IO.getNumHeartbeats
        IO.println s!"{n},{tag},{stop-h}"
