import Recovery

/- AI-assisted probe for Lean #17527. The delayed head d stays stuck.

     root := d 0
     p    := Nat.add wide t
     t    := 0 or b

   The first pass must write back p. The prefix uses the same open a
   throughout. The last argument either contains no other metavariable
   (hit) or adds a single distinct b (late miss). For depth=0 the n
   occurrences carry distinct tags. At depth=16 the n=65536 unfolded
   occurrences instead share only 16 successive Nat.add nodes.
   Measure the helpers in MetaM, outside the exception handler. -/

open Lean Meta

namespace WideRepeat

private def nat := mkConst ``Nat
private def arrow (ty : Expr) := mkForall `x .default nat ty
private def hole (ty : Expr) := mkFreshExprMVar ty .syntheticOpaque

private def delayed (ty : Expr) : MetaM (Expr × MVarId) := do
  let d ← hole (arrow ty)
  withLocalDeclD `x nat fun x => do
    let p ← hole ty
    assignDelayedMVar d.mvarId! #[x] p.mvarId!
    return (d, p.mvarId!)

private def add (a b : Expr) := mkApp2 (mkConst ``Nat.add) a b

private partial def tree (a : Expr) (lo n : Nat) : Expr :=
  if n ≤ 1 then add a (mkNatLit lo)
  else add (tree a lo (n / 2)) (tree a (lo + n / 2) (n - n / 2))

-- Read back the tags independently of the balancing.
private partial def checkTags (e a : Expr) (next : Nat) : Option Nat := do
  guard (e.isAppOfArity ``Nat.add 2)
  let left := e.appFn!.appArg!
  let right := e.appArg!
  if left == a then
    guard (right == mkNatLit next)
    return next + 1
  let mid ← checkTags left a next
  checkTags right a mid

private def sharedSum (a : Expr) (depth : Nat) : Expr := Id.run do
  let mut e := a
  for _ in [:depth] do
    e := add e e
  return e

private def checkShared (e a : Expr) (depth : Nat) : Bool := Id.run do
  let mut cur := e
  for _ in [:depth] do
    unless cur.isAppOfArity ``Nat.add 2 do return false
    let left := cur.appFn!.appArg!
    unless Lean.Meta.Sym.isSameExpr left cur.appArg! do return false
    cur := left
  return cur == a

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

private def exercise (n depth : Nat) : MetaM Unit := do
  let original ← getMCtx
  let a ← hole nat
  let b ← hole nat
  let t ← hole nat
  let (d, p) ← delayed nat
  let root ← hole nat
  let z := mkNatLit 0
  let wide := if depth == 0 then tree a 0 n else sharedSum a depth
  if depth == 0 then
    unless checkTags wide a 0 == some n do throwError "bad tags"
  else
    unless n == 2^depth && checkShared wide a depth do throwError "expected shared children"
  unless (wide.collectMVars {}).result == #[a.mvarId!] do
    throwError "expected one repeated metavariable"
  p.assign (add wide t)
  root.mvarId!.assign (mkApp d z)
  let base ← getMCtx
  for extra in [false, true] do
    setMCtx base
    let last := if extra then b else z
    t.mvarId!.assign last
    let initial ← getMCtx
    let ids := if extra then #[a.mvarId!, b.mvarId!] else #[a.mvarId!]
    let expected := #[d.mvarId!] ++ ids
    let some before ← getExprMVarAssignment? p | throwError "missing initial assignment"
    unless Expr.equal before (add wide t) do throwError "wrong initial pending value"

    -- Check branching and write-back outside timing on a disposable state.
    let once ← instantiateMVars root
    let c ← getMCtx
    let some rhs ← getExprMVarAssignment? p | throwError "missing pending assignment"
    unless (once.collectMVars {}).result == #[d.mvarId!] && Expr.equal rhs (add wide last) do
      throwError "unexpected root or missing ordinary write-back"
    if depth != 0 then
      unless checkShared rhs.appFn!.appArg! a depth do throwError "lost sharing"
    unless (rhs.collectMVars {}).result == ids do throwError "unexpected pending IDs"
    unless rhs.approxDepth ≥ 6 do throwError "shallow term"
    unless rhs.findMVar? (fun _ => true) == some a.mvarId! &&
        rhs.hasAnyMVar (· != a.mvarId!) == extra do
      throwError "wrong first ID or unexpected second ID"
    let predicted := Recovery.openChain? c (c.mvarCounter + 1) d.mvarId! #[]
    unless predicted == (if extra then none else some expected) do
      throwError "unexpected hit or fallback"

    -- Warm both once, then alternate SF and FS from identical contexts.
    for r in [:5] do
      let stockFirst := r % 2 == 1
      let x ← measure initial root.mvarId! (if stockFirst then stock else Recovery.getRecoveryMVars)
      let y ← measure initial root.mvarId! (if stockFirst then Recovery.getRecoveryMVars else stock)
      let (s, f) := if stockFirst then (x, y) else (y, x)
      unless s.ids == expected && f.ids == s.ids do throwError "wrong ordered result"
      unless sameWrites c s.writes && sameWrites c f.writes do
        throwError "unexpected assignment write-back"
      let order := if stockFirst then "SF" else "FS"
      logInfo m!"n={n} depth={depth} round={r} order={order} count={s.ids.size} fallback={extra} distinct={ids.size} stockRaw={s.raw} fastRaw={f.raw} stockNs={s.ns} fastNs={f.ns}"
  setMCtx original

set_option maxHeartbeats 4000000
set_option maxRecDepth 16384

run_meta exercise 8 0
run_meta exercise 128 0
run_meta exercise 2048 0
run_meta exercise 65536 16

end WideRepeat
