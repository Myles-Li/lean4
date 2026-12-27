import Lean

/- AI-assisted experiment for leanprover/lean4#17527. -/
namespace Recovery
open Lean Meta

-- BEGIN PATCH
/-- Look for a single distinct expression metavariable. It can occur more
than once, including in arguments of an ordinary application. Exclude
universe metavariables, which may need their own write-backs. -/
def chainHead? (e : Expr) : Option MVarId := do
  guard (!e.hasLevelMVar)
  let #[d] := (e.collectMVars {}).result | none
  return d

/-- Avoid building a full set for wide terms that will force fallback.
Use the same shallow-term cutoff as Expr.hasAnyMVar. This can only reject. -/
def earlyMiss (e : Expr) : Bool :=
  if e.approxDepth < 6 then false
  else match e.findMVar? (fun _ => true) with
    | none => true
    | some d => e.hasAnyMVar (· != d)

/-- Only accept a complete path ending at an open leaf. Then every delayed
head stays stuck and none of the intervening assignments can reduce further.
A repeated head would repeat its suffix, so it cannot reach the leaf. -/
def openChain? (c : MetavarContext) : Nat → MVarId → Array MVarId → Option (Array MVarId)
  | 0, _, _ => none
  | fuel + 1, d, ids => do
    guard (c.getExprAssignmentCore? d).isNone
    let ids := ids.push d
    let some da := c.getDelayedMVarAssignmentCore? d | return ids
    let p := da.mvarIdPending
    guard (c.getDelayedMVarAssignmentCore? p).isNone
    let some rhs := c.getExprAssignmentCore? p | return ids.push p
    guard (!earlyMiss rhs)
    openChain? c fuel (← chainHead? rhs) ids

/-- Preserve the first instantiation and its write-backs. Start with an empty
collector, as in getMVars. For a miss, use its usual recursion on every
immediate result in order, with the original visited set. -/
def getRecoveryMVars (root : MVarId) : MetaM (Array MVarId) := do
  let e ← instantiateMVars (mkMVar root)
  let s := e.collectMVars {}
  if let #[d] := s.result then
    let c ← getMCtx
    if let some ids := openChain? c (c.mvarCounter + 1) d #[] then
      return ids
  let resume : StateRefT CollectMVars.State MetaM Unit := do
    for id in s.result do
      if let some da ← getDelayedMVarAssignment? id then
        Meta.collectMVars (mkMVar da.mvarIdPending)
  return (← resume.run s).2.result
-- END PATCH

end Recovery
