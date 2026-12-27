import RecoveryBridge

/-!
Differential check of Recovery.getRecoveryMVars, without timing.
Each call starts from the same unnormalized metavariable context. The third
run records whether the chain recognition step would accept that input.
AI-assisted test for leanprover/lean4#17527.
-/

open Lean Meta

namespace RegressionMatrix17527

private def agreesOnKeys (a b : MetavarContext) : Bool :=
  (a.eAssignment.foldl (init := true) fun ok k e =>
    ok && (b.eAssignment.find? k).any (Expr.equal e)) &&
  (a.lAssignment.foldl (init := true) fun ok k u =>
    ok && b.lAssignment.find? k == some u) &&
  (a.dAssignment.foldl (init := true) fun ok k d =>
    ok && (b.dAssignment.find? k).any fun v =>
      d.mvarIdPending == v.mvarIdPending &&
        d.fvars.map ExprStructEq.mk == v.fvars.map ExprStructEq.mk)

private def compareAt (tag : String) (root : MVarId) : MetaM (Bool × Array MVarId) := do
  let start ← getMCtx
  let stock ← getMVars (mkMVar root)
  let a ← getMCtx
  setMCtx start
  let trial ← Recovery.getRecoveryMVars root
  let b ← getMCtx
  setMCtx start
  unless trial == stock do throwError "{tag}: changed ordered result"
  unless agreesOnKeys a b && agreesOnKeys b a do throwError "{tag}: assignment maps changed"
  let first ← instantiateMVars (mkMVar root)
  let c ← getMCtx
  let hit := match (first.collectMVars {}).result with
    | #[d] => Recovery.openChain? c (c.mvarCounter + 1) d #[]
    | _ => none
  setMCtx start
  if let some ids := hit then
    unless ids == stock do throwError "{tag}: recognized path disagrees with stock"
    let s := first.collectMVars {}
    let #[d] := s.result | throwError "{tag}: expected a singleton"
    let some (xs, r) := Recovery.replay ids.size c s d
      | throwError "{tag}: model rejected a recognized path"
    unless xs == ids.toList && agreesOnKeys c r && agreesOnKeys r c do
      throwError "{tag}: bounded replay changed the result or assignments"
  return (hit.isSome, stock)

private def natTy := mkConst ``Nat
private def arrows (n : Nat) (cod : Expr) : Expr := Id.run do
  let mut ty := cod
  for _ in [:n] do ty := mkForall `x .default natTy ty
  return ty

private def hole (ty : Expr) := mkFreshExprMVar ty .syntheticOpaque

-- Both heads have arity two. Each occurs bare, partially applied or fully
-- applied. Vary the last pending assignment and the outer argument.
private def graph (outer inner mode : Nat) (argHole : Bool) : MetaM Bool := do
  let tag := s!"outer={outer} inner={inner} mode={mode} argHole={argHole}"
  let d₂ ← hole (arrows 2 natTy)
  let p₂ ← withLocalDeclD `u natTy fun u => withLocalDeclD `v natTy fun v => do
    let p ← hole natTy
    assignDelayedMVar d₂.mvarId! #[u, v] p.mvarId!
    if mode == 1 then
      p.mvarId!.assign u
    else if mode == 2 then
      -- As in recovery, an ordinary assignment overrides the delayed one.
      d₂.mvarId!.assign (mkLambda `u .default natTy (mkLambda `v .default natTy (mkBVar 0)))
    else if mode == 3 then
      let a ← hole natTy
      let b ← hole natTy
      p.mvarId!.assign (mkApp2 (mkConst ``Nat.add) a b)
    else if mode == 4 || mode == 5 then
      let f ← hole (arrows 1 natTy)
      let a ← hole natTy
      let body := if mode == 4 then mkNatLit 0 else mkBVar 0
      f.mvarId!.assign (mkLambda `w .default natTy body)
      p.mvarId!.assign (mkApp f a)
    return p.mvarId!
  let cod := arrows (2 - inner) natTy
  let d₁ ← hole (arrows 2 cod)
  withLocalDeclD `x natTy fun x => withLocalDeclD `y natTy fun y => do
    let p ← hole cod
    assignDelayedMVar d₁.mvarId! #[x, y] p.mvarId!
    p.mvarId!.assign (mkAppN d₂ (#[x, y].extract 0 inner))
  let arg ← if argHole then hole natTy else pure (mkNatLit 1)
  let root ← hole (arrows (2 - outer) cod)
  root.mvarId!.assign (mkAppN d₁ (#[arg, mkNatLit 2].extract 0 outer))
  let (hit, ids) ← compareAt tag root.mvarId!
  if mode == 0 then
    let expected := if argHole then #[d₁.mvarId!, arg.mvarId!, d₂.mvarId!, p₂]
                    else #[d₁.mvarId!, d₂.mvarId!, p₂]
    unless ids == expected && hit == !argHole do throwError "{tag}: wrong open graph"
  if mode == 2 && (ids.contains d₂.mvarId! || ids.contains p₂) then
    throwError "{tag}: ordinary override ignored"
  if outer == 0 && inner == 2 && mode == 1 then
    unless !hit && ids == #[d₁.mvarId!] do throwError "{tag}: retained stale inner head"
  return hit

-- Put the uncertain domain behind the first delayed assignment. The root
-- itself still has one immediate expression metavariable.
private def domains : MetaM Unit := do
  let ty ← mkFreshExprMVar (mkSort (.succ .zero))
  let root ← hole (arrows 1 (mkForall `y .default ty (mkConst ``True)))
  let (_, middle) ← root.mvarId!.intro1
  let (_, leaf) ← middle.intro1
  let (hit, ids) ← compareAt "domain hole" root.mvarId!
  unless !hit && ids.size == 4 && ids[1]? == some ty.mvarId! && ids.back? == some leaf do
    throwError "wrong expression domain result"
  ty.mvarId!.assign natTy
  let (hit, ids) ← compareAt "solved domain" root.mvarId!
  unless hit && ids.size == 3 && ids.back? == some leaf do
    throwError "first instantiation did not clear solved domain"
  let universeTy := mkSort (← mkFreshLevelMVar)
  let r ← hole (arrows 1 (mkForall `y .default universeTy (mkConst ``True)))
  let (_, q) ← r.mvarId!.intro1
  let (_, last) ← q.intro1
  let (hit, ids) ← compareAt "universe hole" r.mvarId!
  unless !hit && ids.size == 3 && ids.back? == some last do
    throwError "wrong universe domain result"

-- Enumerate all words of length three over four steps. One step is
-- introN (1 or 2), optionally followed by reverting and reintroducing
-- the first binder of this group. Check with the leaf open, then solved.
private def word (code : Nat) : MetaM Unit := do
  let steps := [code % 4, (code / 4) % 4, code / 16]
  let n := (steps.map fun k => 1 + k % 2).sum
  let root ← hole (arrows n (mkConst ``True))
  let mut leaf := root.mvarId!
  let mut links := 0
  for step in steps do
    let (xs, next) ← leaf.introN (1 + step % 2)
    links := links + 1
    leaf := next
    if step ≥ 2 then
      let (ys, rev) ← leaf.revert #[xs[0]!]
      unless ys == #[xs[0]!] do throwError "unexpected dependencies in {steps}"
      let (_, next) ← rev.intro1
      leaf := next
      links := links + 1
  let (hit, ids) ← compareAt s!"open {steps}" root.mvarId!
  unless hit && ids.size == links + 1 && ids.back? == some leaf do
    throwError "unexpected open path {steps}: hit={hit}, size={ids.size}"
  leaf.assign (mkConst ``True.intro)
  let (hit, ids) ← compareAt s!"closed {steps}" root.mvarId!
  unless !hit && ids.isEmpty do throwError "unexpected closed path {steps}"

set_option maxHeartbeats 2000000 in
run_meta do
  let start ← getMCtx
  let mut graphs : Nat := 0
  let mut hits : Nat := 0
  for outer in [:3] do
    for inner in [:3] do
      for mode in [:6] do
        for argHole in [false, true] do
          if outer == 0 && argHole then continue
          if ← graph outer inner mode argHole then hits := hits + 1
          graphs := graphs + 1
          setMCtx start
  unless graphs = 90 ∧ 0 < hits ∧ hits < graphs do throwError "missing graph coverage"
  logInfo m!"graphs={graphs} recognized={hits} fallback={graphs - hits}"
  domains
  setMCtx start
  for code in [:64] do
    word code
    setMCtx start
  logInfo "domains=3 words=64 open=64 closed=64 ordered ids and three assignment maps agree"

end RegressionMatrix17527
