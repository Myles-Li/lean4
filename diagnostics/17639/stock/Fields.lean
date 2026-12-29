import Lean
open Lean Meta

structure Sample where
  log : List Bool
  code : Nat
  valid : Bool

def sample (n : Nat) : Sample := ⟨List.replicate n true, 7, true⟩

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

run_meta do
  let T := mkConst ``Sample
  IO.println "n,form,mode,raw_heartbeats"
  for n in [1, 8, 32, 64, 128] do
    let a := mkApp (mkConst ``sample) (mkNatLit (n+1))
    let b := mkApp (mkConst ``sample) (mkNatLit n)
    withLetDecl `x T a fun x => withLetDecl `y T b fun y => do
      let redex := mkApp (mkLambda .anonymous .default T (mkBVar 0)) b
      let inlineLet := mkLet .anonymous T b (mkBVar 0)
      let info := mkMData KVMap.empty b
      let notBeta ← mkAppM ``id #[b]
      let same := mkApp (mkLambda .anonymous .default T (mkBVar 0)) a
      for (name, l, r) in [("direct",a,b), ("local",a,y), ("two",x,y),
                            ("beta",a,redex), ("inlineLet",a,inlineLet),
                            ("reversed",y,a), ("mdata",a,info),
                            ("id",a,notBeta), ("same",a,same)] do
        for primitive in [false,true] do
          compareField s!"{n},{name}" l r primitive
