import Lean
open Lean Meta Elab Tactic

def P : Nat → Prop
  | 0 => True
  | n+1 => Nat → P n

elab "probe" : tactic => do
  let root ← getMainGoal
  evalTactic (← `(tactic| repeat intro))
  let c ← getMCtx
  let start ← IO.getNumHeartbeats
  let ids ← getMVars (mkMVar root)
  let cost := (← IO.getNumHeartbeats) - start
  let mut samples := #[]
  for i in [0, ids.size / 2, ids.size - 2] do
    setMCtx c
    let some da ← getDelayedMVarAssignment? ids[i]! | throwError "expected delay"
    let h ← IO.getNumHeartbeats
    discard <| instantiateMVars (mkMVar da.mvarIdPending)
    samples := samples.push ((← IO.getNumHeartbeats) - h)
  setMCtx c
  logInfo m!"ids={ids.size} collect={cost} samples={samples}"

example : P 500 := by probe; exact True.intro
example : P 1000 := by probe; exact True.intro
