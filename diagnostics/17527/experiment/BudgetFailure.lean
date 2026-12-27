import Lean

/- A deliberate deterministic timeout after real introductions. Only this
   check uses a low limit. Recovery itself has the ordinary command budget. -/
open Lean Elab Tactic

set_option Elab.async false
elab "timeoutHere" : tactic => do
  Core.checkMaxHeartbeatsCore "probe17527" `maxHeartbeats 1000
  throwError "unexpectedly below the local cap"

def LimitGoal : Nat → Prop
  | 0 => True
  | n+1 => Nat → LimitGoal n

theorem limited : LimitGoal 256 := by
  repeat intro
  timeoutHere
  exact True.intro

run_meta do
  let .thmInfo info ← getConstInfo ``limited | throwError "lost theorem"
  unless info.value.hasSorry && !info.value.hasExprMVar do
    throwError "unexpected error recovery"

theorem afterLimit : True := True.intro
#print axioms afterLimit
