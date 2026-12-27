import Lean

open Lean Meta

/- AI-assisted diagnostic for leanprover/lean4#17527.
   Compare the stock collector against a tempting shortcut on the same initial
   assignment table. All three delayed heads get their scope argument. -/
namespace DelayProbe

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

-- The first two steps use real intro1. The last one adds an extra
-- argument ?u to a delayed application. Vary only the body of the function.
private def verifyDelay (drop : Bool) : MetaM Unit := do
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
  let saved ← getMCtx
  let actual ← getMVars root
  setMCtx saved
  let e ← instantiateMVars root
  let first := e.collectMVars {}
  let second := (← assigned p₁).collectMVars first
  let third := (← assigned p₂).collectMVars second
  let shortcut := third.result
  unless first.result == #[d₁] && second.result == #[d₁, d₂] do
    throwError "unexpected intermediate assignments"
  if drop then
    unless actual == #[d₁] && shortcut == #[d₁, d₂] do
      throwError "discarded parameter case changed"
  else
    unless actual == #[d₁, d₂, u.mvarId!] && shortcut == actual do
      throwError "retained parameter case changed"
  logInfo m!"drop={drop} stock={actual.size} shortcut={shortcut.size} match={actual == shortcut}"

run_meta verifyDelay true
run_meta verifyDelay false

end DelayProbe
