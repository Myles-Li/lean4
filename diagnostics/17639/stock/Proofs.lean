import Lean
open Lean Meta

structure Sample where
  log : List Bool
  code : Nat
  valid : Bool

def sample (n : Nat) : Sample := ⟨List.replicate n true, 7, true⟩

theorem direct : (sample 129).code = (sample 128).code := rfl
theorem localVal : (sample 129).code = (sample 128).code :=
  let p := sample 128
  show (sample 129).code = p.code from rfl
theorem innerLet : (sample 129).code = (let p := sample 128; p).code := rfl
theorem beta : (sample 129).code = ((fun s : Sample => s) (sample 128)).code := rfl
theorem fixedCode (n : Nat) : (sample n).code = 7 := rfl
theorem betaUsingLemma : (sample 129).code = ((fun s : Sample => s) (sample 128)).code :=
  (fixedCode 129).trans (fixedCode 128).symm
theorem betaVia : (sample 129).code = ((fun s : Sample => s) (sample 128)).code := by
  exact Eq.trans (show (sample 129).code = 7 from rfl) (show 7 = ((fun s : Sample => s) (sample 128)).code from rfl)
theorem betaReverse : ((fun s : Sample => s) (sample 128)).code = (sample 129).code := rfl

#print axioms betaUsingLemma
#print axioms betaVia
#print axioms beta
run_meta do
  let env := (← getEnv).toKernelEnv
  let name := (← IO.getEnv "TEST_PROOF").getD "direct"
  let nm := Name.mkSimple name
  let .thmInfo d ← getConstInfo nm | throwError "not a theorem"
  let n := nm ++ `checkedAgain
  let thm := Declaration.thmDecl { d with name := n, all := [n] }
  let budget := ((← IO.getEnv "TEST_BUDGET").getD "20000").toNat!.toUSize
  match env.addDeclCore budget 1024 thm none with
  | .ok _ => IO.println s!"{nm} {budget}: accepted"
  | .error .deterministicTimeout => IO.println s!"{nm} {budget}: deterministic timeout"
  | .error ex => throwKernelException ex
