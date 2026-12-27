import Recovery

/- AI-assisted miss-path probe for Lean #17527.

   Each dᵢ has one scope argument and points to pᵢ. X is a balanced sum
   with n distinct open leaves. The initial root pass encounters the open
   argument v before beta reduction discards it and writes p₂ := fun _ => 0.

       root := d₁ 0
       p₁   := d₂ 0 X
       p₂   := d₃ 0 v
       p₃   := fun _ _ => 0

   On the stock path the next instantiation discards X before the structural
   visitor sees it. The singleton test on the stored p₁ can scan all of X
   before falling back. Native instantiation still visits X on both paths.
   This measures the two helpers in MetaM, outside the exception handler. -/

open Lean Meta

namespace WideMiss

private def nat := mkConst ``Nat
private def arrow (ty : Expr) := mkForall `x .default nat ty
private def hole (ty : Expr) := mkFreshExprMVar ty .syntheticOpaque

private def delayed (ty : Expr) : MetaM (Expr × MVarId) := do
  let d ← hole (arrow ty)
  withLocalDeclD `x nat fun x => do
    let p ← hole ty
    assignDelayedMVar d.mvarId! #[x] p.mvarId!
    return (d, p.mvarId!)

private partial def tree (n : Nat) : MetaM Expr := do
  if n ≤ 1 then return ← hole nat
  let a ← tree (n / 2)
  let b ← tree (n - n / 2)
  return mkApp2 (mkConst ``Nat.add) a b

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

private structure Sample where
  ids : Array MVarId
  writes : MetavarContext
  raw : Nat
  ns : Nat

private def measure (initial : MetavarContext) (root : MVarId)
    (collect : MVarId → MetaM (Array MVarId)) : MetaM Sample := do
  setMCtx initial
  let h0 ← IO.getNumHeartbeats
  let t0 ← IO.monoNanosNow
  let ids ← collect root
  let t1 ← IO.monoNanosNow
  let h1 ← IO.getNumHeartbeats
  return ⟨ids, ← getMCtx, h1 - h0, t1 - t0⟩

private def stock (root : MVarId) : MetaM (Array MVarId) :=
  getMVars (mkMVar root)

private def exercise (n : Nat) : MetaM Unit := do
  let original ← getMCtx
  let x ← tree n
  let leaves := (x.collectMVars {}).result
  unless leaves.size == n do throwError "expected {n} distinct leaves"
  let v ← hole nat
  let (d₁, p₁) ← delayed nat
  let (d₂, p₂) ← delayed (arrow nat)
  let (d₃, p₃) ← delayed (arrow (arrow nat))
  let z := mkNatLit 0
  p₁.assign (mkApp2 d₂ z x)
  p₂.assign (mkApp2 d₃ z v)
  p₃.assign (mkLambda `v .default nat (mkLambda `w .default nat z))
  let root ← hole nat
  root.mvarId!.assign (mkApp d₁ z)
  let initial ← getMCtx

  -- Check the mechanism outside the timing window on a disposable state.
  let once ← instantiateMVars root
  let c ← getMCtx
  let expected := #[d₁.mvarId!]
  unless (once.collectMVars {}).result == expected do
    throwError "expected exactly the outer head after one root call"
  let some first ← getExprMVarAssignment? p₁ | throwError "missing first pending target"
  let some second ← getExprMVarAssignment? p₂ | throwError "missing second pending target"
  let scanned := (first.collectMVars {}).result
  unless scanned == #[d₂.mvarId!] ++ leaves do throwError "wrong stored first target"
  unless second.isLambda && !second.hasMVar do throwError "missing write-back to p₂"
  unless (Recovery.openChain? c (c.mvarCounter + 1) d₁.mvarId! #[]).isNone do
    throwError "expected fallback"
  unless (← instantiateMVars (mkMVar p₁)) == z do
    throwError "the next instantiation should discard the sum"

  -- Round zero warms both helpers. Rounds 1..4 use SF, FS, SF, FS.
  -- Both calls in every pair start from the same pre-instantiation context.
  for r in [:5] do
    let stockFirst := r % 2 == 1
    let a ← measure initial root.mvarId! (if stockFirst then stock else Recovery.getRecoveryMVars)
    let b ← measure initial root.mvarId! (if stockFirst then Recovery.getRecoveryMVars else stock)
    let (s, f) := if stockFirst then (a, b) else (b, a)
    unless s.ids == expected && f.ids == s.ids do throwError "wrong ordered result"
    unless sameWrites s.writes f.writes do throwError "assignment tables differ"
    let order := if stockFirst then "SF" else "FS"
    logInfo m!"n={n} round={r} order={order} count={s.ids.size} fallback=true scanned={scanned.size} stockRaw={s.raw} fastRaw={f.raw} stockNs={s.ns} fastNs={f.ns}"
  setMCtx original

set_option maxHeartbeats 4000000
set_option maxRecDepth 16384

run_meta exercise 8
run_meta exercise 128
run_meta exercise 2048

end WideMiss
