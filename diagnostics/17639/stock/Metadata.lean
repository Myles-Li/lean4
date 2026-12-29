import Lean
open Lean Meta

structure Sample where
  log : List Bool
  code : Nat
  valid : Bool

def sample (n : Nat) : Sample := ⟨List.replicate n true, 7, true⟩

-- The two expressions here are closed. Both declare a theorem with the same
-- proof. Only the right argument of the projection receives a metadata node.
run_meta do
  let env ← getEnv
  let ctx ← getLCtx
  let useSample (n : Nat) := mkApp (mkConst ``sample) (mkNatLit n)
  let readCode (e : Expr) := mkApp (mkConst ``Sample.code) e
  let a := useSample 129
  let b := useSample 128
  let annotated := mkMData KVMap.empty b
  let lhs := readCode a
  let rhs := readCode b
  let tagged := readCode annotated
  let target ← mkEq lhs rhs
  let target2 ← mkEq lhs tagged
  unless annotated.isMData && target != target2 && annotated.consumeMData == b && target2.getAppArgs[2]! == tagged && target.getAppArgs[2]! == rhs do
    throwError "metadata check failed"
  let prf ← mkEqRefl lhs
  let kenv := env.toKernelEnv
  let label := (← IO.getEnv "TEST_METADATA").getD "plain"
  unless label == "plain" || label == "emptyMetadata" do throwError "unknown case"
  let ty := if label == "plain" then target else target2
  let .ok _ := Kernel.check env ctx ty | throwError "invalid target"
  let decl := Declaration.thmDecl { name := `sampleTest, levelParams := [], type := ty, value := prf }
  let budget := ((← IO.getEnv "TEST_BUDGET").getD "20000").toNat!.toUSize
  match kenv.addDeclCore budget 1024 decl none with
  | .ok _ => IO.println s!"{label} {budget}: accepted"
  | .error .deterministicTimeout => IO.println s!"{label} {budget}: deterministic timeout"
  | .error ex => throwKernelException ex
