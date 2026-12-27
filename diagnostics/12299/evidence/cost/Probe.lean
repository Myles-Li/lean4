-- SPDX-License-Identifier: MIT
-- A driver appends calls of #slice_cost, one per expression.
import Lean

open Lean Meta Elab
set_option Elab.async false

namespace SliceCost

-- Count nodes of the unfolded Expr tree and distinct subexpressions.
-- A cache makes the first count affordable even when there is sharing.
abbrev Sizes := Std.HashMap Expr Nat

private def measure (e : Expr) : StateM Sizes Nat := do
  if let some n := (← get)[e]? then return n
  let n ← match e with
    | .app f a | .lam _ f a _ | .forallE _ f a _ => do
      pure (1 + (← measure f) + (← measure a))
    | .letE _ t a b _ => do
      pure (1 + (← measure t) + (← measure a) + (← measure b))
    | .mdata _ a | .proj _ _ a => do
      pure (1 + (← measure a))
    | _ => pure 1
  modify (·.insert e n)
  return n

private def sizes (e : Expr) : Nat × Nat :=
  let (n, seen) := (measure e).run {}
  (n, seen.size)

elab "#slice_cost " tag:ident " : " t:term : command =>
  Command.runTermElabM fun _ => do
    let e ← Term.elabTerm t none
    Term.synthesizeSyntheticMVarsNoPostponing
    let e ← instantiateMVars e
    if e.hasExprMVar then throwError "unresolved input"
    let ctx ← Simp.mkContext (simpTheorems := #[← getSimpTheorems])
      (congrTheorems := ← getSimpCongrTheorems)
    let procs := #[← Simp.getSimprocs]
    let h ← IO.getNumHeartbeats
    let (r, st) ← Meta.simpCore e ctx procs
    let hb := (← IO.getNumHeartbeats) - h
    let (s, st2) ← Meta.simpCore r.expr ctx procs
    let (input, _) := sizes e
    let (tree, dag) := sizes r.expr
    let proof := r.proof?.map (fun p => (sizes p).2) |>.getD 0
    let stable := r.expr == s.expr
    let pretty ← if tree > 2000 then pure "<over 2000 nodes>" else do
      pure ((← ppExpr r.expr).pretty 20000)
    logInfo m!"DATA {tag.getId} {hb} {st.numSteps} {st2.numSteps} {input} {tree} {dag} {proof} {stable} {pretty}"

end SliceCost
