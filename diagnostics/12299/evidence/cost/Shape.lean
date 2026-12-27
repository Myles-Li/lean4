-- SPDX-License-Identifier: MIT
import Lean
open Lean Meta Elab
set_option Elab.async false

namespace SliceShape

private def expand (t : Syntax) : TermElabM Expr := do
  let e ← Term.elabTerm t none
  Term.synthesizeSyntheticMVarsNoPostponing
  let mut e ← instantiateMVars e
  for _ in [:64] do
    match e.consumeMData with
    | .letE _ _ v body _ => e := body.instantiate1 v
    | _ => break
  if e.isLet || e.hasExprMVar then throwError "incomplete output model"
  return e

elab "#slice_shape " tag:ident " : " t:term " EXPECT " big:term " OR " small:term : command =>
  Command.runTermElabM fun _ => do
    let e ← expand t
    let a ← expand big
    let b ← expand small
    let ctx ← Simp.mkContext (simpTheorems := #[← getSimpTheorems])
      (congrTheorems := ← getSimpCongrTheorems)
    let (r, _) ← Meta.simpCore e ctx #[← Simp.getSimprocs]
    if r.expr == a then
      logInfo m!"MATCH {tag.getId} long"
    else if r.expr == b then
      logInfo m!"MATCH {tag.getId} short"
    else
      throwError "neither model matched {tag.getId}"

end SliceShape
