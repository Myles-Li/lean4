import Recovery

/- AI-assisted stress cases for the single-distinct-id recognizer.
   Run after compiling Recovery.lean. No timing and no admitted proof.
   Every result is compared to the ordered ids and assignment tables of
   stock getMVars, beginning from the same metavariable context. -/

open Lean Meta

namespace RepeatedProbe

private def nat := mkConst ``Nat
private def arrow (a b : Expr) := mkForall `x .default a b
private def fn := arrow nat nat
private def binary := arrow nat fn
private def hole (ty : Expr) := mkFreshExprMVar ty .syntheticOpaque
private def add (a b : Expr) := mkApp2 (mkConst ``Nat.add) a b

-- A literal lambda is visited structurally by instantiateMVars. Installing
-- it as the value of an ordinary metavariable can trigger beta reduction.
private def ignore3 : Expr :=
  mkLambda `f .default binary <|
  mkLambda `g .default fn <|
  mkLambda `x .default nat (mkNatLit 7)

private def delayed2 : MetaM (Expr × MVarId) := do
  let d ← hole binary
  withLocalDeclD `x nat fun x => withLocalDeclD `y nat fun y => do
    let p ← hole nat
    assignDelayedMVar d.mvarId! #[x, y] p.mvarId!
    return (d, p.mvarId!)

private def included (a b : MetavarContext) : Bool :=
  (a.eAssignment.foldl (init := true) fun same k x =>
    same && (b.eAssignment.find? k).any (Expr.equal x)) &&
  (a.lAssignment.foldl (init := true) fun same k u =>
    same && b.lAssignment.find? k == some u) &&
  (a.dAssignment.foldl (init := true) fun same k x =>
    same && (b.dAssignment.find? k).any fun y =>
      x.mvarIdPending == y.mvarIdPending &&
        x.fvars.map ExprStructEq.mk == y.fvars.map ExprStructEq.mk)

private def sameWrites (a b : MetavarContext) : Bool :=
  included a b && included b a

-- Hide the expression behind one fresh delayed assignment. The structural
-- visitor sees just the outer id on the first step unless the term closes.
private def compareCase (label : String) (rhs : Expr) (expectedTail : Array MVarId)
    (wantHit : Bool) (closes := false) (writtenLevel : Option LMVarId := none) : MetaM Unit := do
  let beforeCheck ← getMCtx
  unless (← inferType rhs) == nat do throwError "{label}: expected Nat"
  setMCtx beforeCheck
  let outer ← hole fn
  withLocalDeclD `z nat fun z => do
    let pending ← hole nat
    assignDelayedMVar outer.mvarId! #[z] pending.mvarId!
    pending.mvarId!.assign rhs
  let root ← hole nat
  root.mvarId!.assign (mkApp outer (mkNatLit 0))
  let initial ← getMCtx
  let expected := if closes then #[] else #[outer.mvarId!] ++ expectedTail
  let stock ← getMVars root
  let stockWrites ← getMCtx
  setMCtx initial
  let got ← Recovery.getRecoveryMVars root.mvarId!
  let candidateWrites ← getMCtx
  setMCtx initial
  let e ← instantiateMVars root
  let first := (e.collectMVars {}).result
  let c ← getMCtx
  if let some k := writtenLevel then
    let some (.mvar _) := initial.lAssignment.find? k
      | throwError "{label}: expected an uncompressed universe assignment"
    unless c.lAssignment.find? k == some Level.zero do
      throwError "{label}: missing first-pass level write-back"
  let hit := match first with
    | #[d] => (Recovery.openChain? c (c.mvarCounter + 1) d #[]).isSome
    | _ => false
  unless first == (if closes then #[] else #[outer.mvarId!]) do
    throwError "{label}: wrong initial ids"
  unless stock == expected do
    throwError "{label}: expected {expected.map (·.name)}, got {stock.map (·.name)}"
  unless got == stock && sameWrites candidateWrites stockWrites do
    throwError "{label}: different ordered ids or assignments"
  unless hit == wantHit do throwError "{label}: unexpected hit={hit}"
  if hit && !sameWrites c stockWrites then
    throwError "{label}: an accepted suffix needed further writes"
  logInfo m!"{label} hit={hit} count={got.size}"
  setMCtx initial

private def exercise : MetaM Unit := do
  let original ← getMCtx
  let (d, p) ← delayed2
  let (d', p') ← delayed2
  let zero := mkNatLit 0
  let one := mkNatLit 1
  let two := mkNatLit 2
  let part := mkApp d zero
  let full := mkApp2 d one two
  let mixed := mkApp3 ignore3 d part full
  let ids := #[d.mvarId!, p]
  compareCase "bare" (mkApp (mkLambda `f .default binary zero) d) ids true
  compareCase "partial" (mkApp (mkLambda `f .default fn zero) part) ids true
  compareCase "mixed-arities" mixed ids true
  compareCase "shared-application" (add full full) ids true
  compareCase "different-arguments" (add full (mkApp2 d zero one)) ids true
  compareCase "same-head-inside-argument" (mkApp2 d full one) ids true
  compareCase "unused-let" (.letE `k nat full zero true) ids true
  compareCase "two-heads" (mkApp3 ignore3 d (mkApp d' zero) full)
    #[d.mvarId!, d'.mvarId!, p, p'] false
  let aliasHead ← hole binary
  let some a ← getDelayedMVarAssignment? d.mvarId! | throwError "missing descriptor"
  assignDelayedMVar aliasHead.mvarId! a.fvars p
  compareCase "two-heads-same-pending" (add full (mkApp2 aliasHead zero one))
    #[d.mvarId!, aliasHead.mvarId!, p] false
  let f ← hole (← inferType ignore3)
  f.mvarId!.assign ignore3
  compareCase "assigned-function-drops-all" (mkApp3 f d part full) #[] false true
  let u ← mkFreshLevelMVar
  let v ← mkFreshLevelMVar
  let .mvar ku := u | throwError "expected a universe metavariable"
  let .mvar kv := v | throwError "expected a universe metavariable"
  let levelCase := mkApp (mkLambda `T .default (mkSort (.succ u)) full) (mkSort u)
  unless (levelCase.collectMVars {}).result == #[d.mvarId!] && levelCase.hasLevelMVar do
    throwError "universe guard would not be exercised"
  compareCase "unresolved-level" levelCase ids false
  assignLevelMVar ku v
  assignLevelMVar kv .zero
  compareCase "resolved-level" levelCase ids true (writtenLevel := some ku)
  let saved ← getMCtx
  p.assign (add (mkApp2 d' zero one) (mkApp2 d' one two))
  compareCase "two-repeated-layers" mixed #[d.mvarId!, d'.mvarId!, p'] true
  setMCtx saved
  p.assign one
  compareCase "closed-pending-bare-survives" mixed #[d.mvarId!] false
  setMCtx original

run_meta exercise

end RepeatedProbe
