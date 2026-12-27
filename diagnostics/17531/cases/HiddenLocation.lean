import Lean
open Lean Elab Tactic

set_option linter.unusedVariables false

-- Select the older h by identity. Only expose_names makes it accessible.
example {α : Type} (P : α → Prop) (a b : α) (e : a = b)
    (h : P a) (h : P a) (sample : P b) : True := by
  run_tac withMainContext do
    let ctx ← getLCtx
    let some e := ctx.findFromUserName? `e | failure
    let some h := ctx.findDecl? fun d => if d.userName == `h then some d else none | failure
    let some sample := ctx.findFromUserName? `sample | failure
    Lean.Meta.Tactic.TryThis.addRewriteSuggestion (← getRef) [(e.toExpr, false)]
      (type? := .some sample.type) (loc? := some h.toExpr)
      (checkState? := some (← saveState))
  guard_hyp h : P a
  (expose_names; rw [e] at h_1)
  guard_hyp h : P a
  guard_hyp h_1 : P b
  trivial
