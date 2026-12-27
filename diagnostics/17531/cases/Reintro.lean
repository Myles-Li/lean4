import Lean
open Lean Elab Tactic

set_option linter.unusedVariables false

-- Reintroducing c after the first step changes its id. The candidate conservatively
-- rejects the valid final type in this API-only example. The manual control works.
-- Reject a claim that the final result equals the intermediate type.
example {α : Type} (P : α → Prop) (a b : α) (e : a = b)
    (h : P a) (c : α) (f : c = b) (mid : P b) (final : P c) : P b ∧ P a := by
  constructor
  run_tac withMainContext do
    let ctx ← getLCtx
    let some e := ctx.findFromUserName? `e | failure
    let some f := ctx.findFromUserName? `f | failure
    let some h := ctx.findFromUserName? `h | failure
    for name in [`final, `mid] do
      let some sample := ctx.findFromUserName? name | failure
      Lean.Meta.Tactic.TryThis.addRewriteSuggestion (← getRef) [(e.toExpr, false), (f.toExpr, true)]
        (type? := .some sample.type) (loc? := some h.toExpr)
        (checkState? := some (← saveState))
  guard_hyp h : P a
  rw [e, ← f] at h
  guard_hyp h : P c
  exact mid
  guard_hyp h : P a
  exact h
