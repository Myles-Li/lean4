import Lean
open Lean Meta

structure Sample where
  log : List Bool
  code : Nat
  valid : Bool

-- Both logs have 129 entries. Only index p differs, counting from zero.
def makeLog (p : Nat) (flag : Bool) : List Bool :=
  List.replicate p true ++ (flag :: List.replicate (128 - p) true)

theorem fixedLength (p : Nat) (hp : p ≤ 128) (flag : Bool) :
    (makeLog p flag).length = 129 := by
  simp [makeLog]
  omega

def testSample (p : Nat) (flag : Bool) : Sample :=
  ⟨makeLog p flag, 7, true⟩

def fromLog (xs : List Bool) : Sample := ⟨xs, 7, true⟩

def literalSample (p : Nat) (flag : Bool) : Expr := Id.run do
  let T := mkConst ``Bool
  let mut xs := mkApp (mkConst ``List.nil [.zero]) T
  let cons := mkApp (mkConst ``List.cons [.zero]) T
  for j in [:129] do
    let x := if p == 128 - j && !flag then mkConst ``Bool.false else mkConst ``Bool.true
    xs := mkApp2 cons x xs
  return mkApp (mkConst ``fromLog) xs

def compareField (tag : String) (a b : Expr) (primitive := false) : MetaM Unit := do
  let env ← getEnv
  let ctx ← getLCtx
  let field := if primitive then mkProj ``Sample 1 else mkApp (mkConst ``Sample.code)
  let lhs := field a
  let rhs := field b
  unless (Kernel.check env ctx lhs).isOk && (Kernel.check env ctx rhs).isOk do
    throwError "ill-typed field"
  let mode := if primitive then "proj" else "accessor"
  let t₀ ← IO.getNumHeartbeats
  match Kernel.isDefEq env ctx lhs rhs with
  | .ok true =>
    let t₁ ← IO.getNumHeartbeats
    IO.println s!"{tag},{mode},{t₁-t₀}"
  | .ok false => throwError "unexpected inequality in {tag}"
  | .error ex => throwKernelException ex

-- Position p is zero-based. Build each pair before starting its counter.
run_meta do
  IO.println "first_difference,construction,form,mode,raw_heartbeats"
  for p in [0, 1, 8, 32, 64, 128] do
    let inside (flag : Expr) := mkApp2 (mkConst ``testSample) (mkNatLit p) flag
    let outside (flag : Expr) :=
      mkApp (mkConst ``fromLog) (mkApp2 (mkConst ``makeLog) (mkNatLit p) flag)
    let t := mkConst ``Bool.true
    let f := mkConst ``Bool.false
    for (kind, a, b) in [("inside", inside t, inside f),
                         ("outside", outside t, outside f),
                         ("literal", literalSample p true, literalSample p false)] do
      for (name, r) in [("direct",b),("mdata",mkMData KVMap.empty b)] do
        for primitive in [false,true] do
          compareField s!"{p},{kind},{name}" a r primitive
