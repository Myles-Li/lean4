import Lean

/- AI-assisted control for leanprover/lean4#17527. Run with lean -j1.

   Keep the root, ordered output, incoming edge counts, leaf slots and even
   the shared right-hand-side objects fixed. Only permute those objects.
   With zero-based indices the first eight heads have no incoming pending
   edge. Each other head has exactly one. The last eight point to the same
   open leaf. The balanced layout uses eight paths of equal length.
   The skew layout uses one long path and seven paths of two nodes each.
   At n=16 the permutations coincide, providing a negative control. -/

open Lean Meta

namespace PermutationProbe

private def profilePermutation (n rounds : Nat) : MetaM Unit := do
  unless n ≥ 16 ∧ n % 8 = 0 do throwError "expected a multiple of eight, at least sixteen"
  let original ← getMCtx
  let nat := mkConst ``Nat
  let leaf ← mkFreshExprMVar nat .syntheticOpaque
  let mut heads : Array MVarId := #[]
  let mut targets : Array MVarId := #[]
  let mut terms : Array Expr := #[]
  let mut root := mkNatLit 0
  for _ in [:n] do
    let (head, pending) ← withLocalDeclD `x nat fun x => do
      let p ← mkFreshExprMVar nat .syntheticOpaque
      let .lam _ _ (.app (.mvar d) (.bvar 0)) _ ← mkLambdaFVars #[x] p
        | throwError "unexpected delayed abstraction"
      let some a ← getDelayedMVarAssignment? d | throwError "missing delayed assignment"
      unless a.mvarIdPending == p.mvarId! && a.fvars == #[x] do
        throwError "wrong pending target"
      return (d, p.mvarId!)
    let term := mkApp (mkMVar head) (mkNatLit 0)
    root := mkApp2 (mkConst ``Nat.add) root term
    heads := heads.push head
    targets := targets.push pending
    terms := terms.push term
  let expected := heads.push leaf.mvarId!
  unless (root.collectMVars {}).result == heads do throwError "root order mismatch"
  let base ← getMCtx
  for r in [:rounds] do
    for skew in (if r % 2 == 0 then [false, true] else [true, false]) do
      setMCtx base
      let mut incoming := Array.replicate n 0
      for i in [:(n-8)] do
        let j := if !skew then i + 8 else if i == 0 then 8 else if i < 8 then n - 8 + i else i + 1
        unless i < j ∧ j < n do throwError "edge out of range"
        incoming := incoming.set! j (incoming[j]! + 1)
        targets[i]!.assign terms[j]!
      for i in [:n] do
        unless incoming[i]! == (if i < 8 then 0 else 1) do throwError "not a permutation"
        if i ≥ n - 8 then targets[i]!.assign leaf
      let saved ← getMCtx
      let h0 ← IO.getNumHeartbeats
      let t0 ← IO.monoNanosNow
      let vs ← getMVars root
      let t1 ← IO.monoNanosNow
      let h1 ← IO.getNumHeartbeats
      unless vs == expected do throwError "stock collector changed ids or order"
      setMCtx saved
      let h2 ← IO.getNumHeartbeats
      let t2 ← IO.monoNanosNow
      let e ← instantiateMVars root
      let t3 ← IO.monoNanosNow
      let h3 ← IO.getNumHeartbeats
      unless e == root do throwError "the root should stay open and unchanged"
      logInfo m!"n={n} round={r+1} skew={skew} count={vs.size} raw={h1-h0} ns={t1-t0} onceRaw={h3-h2} onceNs={t3-t2}"
  setMCtx original

set_option maxRecDepth 16384
set_option maxHeartbeats 4000000

run_meta profilePermutation 16 2
run_meta profilePermutation 128 4
run_meta profilePermutation 256 4
run_meta profilePermutation 512 4

end PermutationProbe
