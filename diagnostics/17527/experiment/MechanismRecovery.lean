import Recovery

/- AI-assisted differential test for the local Recovery.lean experiment.
   The first two links are real introductions. The third delayed head takes
   an extra argument. A constant function will drop it, identity retains it.
   Vary the root independently, including a shared application, two distinct
   uses of the same head, and a bare head. Check the single-pass fallback. -/

open Lean Meta

namespace RecoveryProbe

private def assigned (id : MVarId) : MetaM Expr := do
  let some e ← getExprMVarAssignment? id | throwError "missing direct assignment"
  return e

private def bridge (id pending : MVarId) : MetaM MVarId := do
  let .lam _ _ (.app (.mvar d) (.bvar 0)) _ ← assigned id
    | throwError "expected a lambda with a delayed head"
  let some a ← getDelayedMVarAssignment? d | throwError "missing delayed assignment"
  unless a.mvarIdPending == pending && a.fvars.size == 1 do
    throwError "unexpected pending target"
  return d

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

private def verifyRecovery (variant : Nat) (drop closed : Bool) : MetaM Unit := do
  let nat := mkConst ``Nat
  let arr := fun cod => mkForall Name.anonymous .default nat cod
  let root ← mkFreshExprMVar (arr (arr (arr nat))) .syntheticOpaque
  let (_, p₁) ← root.mvarId!.intro1
  let (_, p₂) ← p₁.intro1
  let d₁ ← bridge root.mvarId! p₁
  let d₂ ← bridge p₁ p₂
  let u ← mkFreshExprMVar nat
  p₂.withContext do
    withLocalDeclD `z nat fun z => do
      let p₃ ← mkFreshExprMVar (arr nat) .syntheticOpaque
      let .lam _ _ (.app (.mvar d₃) (.bvar 0)) _ ← mkLambdaFVars #[z] p₃
        | throwError "expected a delayed abstraction"
      let some a ← getDelayedMVarAssignment? d₃ | throwError "missing third assignment"
      unless a.mvarIdPending == p₃.mvarId! && a.fvars == #[z] do
        throwError "unexpected third assignment"
      let rhs := mkLambda `z .default nat (mkApp2 (mkMVar d₃) (mkBVar 0) u)
      let f := mkLambda `w .default nat (if drop then mkNatLit 0 else mkBVar 0)
      unless (← inferType rhs) == (← p₂.getType) && (← inferType f) == (arr nat) do
        throwError "assignment type mismatch"
      p₂.assign rhs
      p₃.mvarId!.assign f
  if closed then u.mvarId!.assign (mkNatLit 1)
  let testRoot ← match variant with
    | 0 => pure root.mvarId!
    | 1 | 2 => do
      let app := fun a => mkApp3 (mkMVar d₁) (mkNatLit a) (mkNatLit 0) (mkNatLit 0)
      let left := app 1
      let right := if variant == 1 then left else app 2
      let sum ← mkFreshExprMVar nat .syntheticOpaque
      sum.mvarId!.assign (mkApp2 (mkConst ``Nat.add) left right)
      pure sum.mvarId!
    | _ => pure d₁
  let expr := mkMVar testRoot
  let saved ← getMCtx
  let stock ← getMVars expr
  let stockWrites ← getMCtx
  setMCtx saved
  let got ← Recovery.getRecoveryMVars testRoot
  let gotWrites ← getMCtx
  setMCtx saved
  let once ← instantiateMVars expr
  let afterOne ← getMCtx
  let first := (once.collectMVars {}).result
  let hit := match first with
    | #[d] => (Recovery.openChain? afterOne (afterOne.mvarCounter + 1) d #[]).isSome
    | _ => false
  let restarted ← getMVars expr
  let bare := variant == 3
  let expected :=
    if closed then (if bare then #[d₁] else #[])
    else if drop then (if bare then #[d₁, d₂] else #[d₁])
    else #[d₁, d₂, u.mvarId!]
  unless stock == expected do
    throwError "variant={variant} drop={drop} closed={closed} unexpected stock size {stock.size}"
  unless got == stock && sameWrites gotWrites stockWrites do
    throwError "variant={variant} drop={drop} closed={closed} different ids or assignments"
  unless hit == (!closed && !bare && !drop) do
    throwError "variant={variant} drop={drop} closed={closed} unexpected hit={hit}"
  if hit && !sameWrites afterOne stockWrites then
    throwError "an accepted suffix needed further writes"
  -- A naive fallback that restarts getMVars on the original root loses d₁.
  if drop && !closed && !bare then
    unless first == #[d₁] && restarted.isEmpty && stock == #[d₁] do
      throwError "negative control did not distinguish the fallback"
  logInfo m!"variant={variant} drop={drop} closed={closed} hit={hit} stock={stock.size} restarted={restarted.size}"
  setMCtx saved

run_meta do
  let init ← getMCtx
  for variant in [:4] do
    for drop in [true, false] do
      for closed in [false, true] do
        setMCtx init
        verifyRecovery variant drop closed
  setMCtx init

end RecoveryProbe
