import Lean
open Lean Meta

structure Record where
  log : List Bool
  code : Nat

def record (xs : List Bool) : Record := ⟨xs, 7⟩

set_option maxRecDepth 4096 in
theorem simple : (record (List.replicate 257 true)).code =
    (record (List.replicate 256 true)).code := rfl

theorem byCode : (record (List.replicate 257 true)).code =
    (record (List.replicate 256 true)).code :=
  Eq.trans (show (record (List.replicate 257 true)).code = 7 from rfl)
    (show 7 = (record (List.replicate 256 true)).code from rfl)

#print axioms simple
#print axioms byCode

-- The two replay steps below use the session default recursion depth.
-- This independent kernel run contains only one addDeclCore on the tested proof.
run_meta do
  let env := (← getEnv).toKernelEnv
  let depth := maxRecDepth.get (← getOptions)
  let .thmInfo d ← getConstInfo ``simple | throwError "not a theorem"
  let n := `checkedAgain
  let thm := Declaration.thmDecl { d with name := n, all := [n] }
  match env.addDeclCore 2000000 depth.toUSize thm none with
  | .ok _ => IO.println s!"kernel accepted the existing proof at depth {depth}"
  | .error ex => throwKernelException ex

-- Comparing just the two sides in the elaborator. This can fail at default depth.
run_meta do
  let .thmInfo d ← getConstInfo ``simple | throwError "not a theorem"
  let a := d.type.getAppArgs[1]!
  let b := d.type.getAppArgs[2]!
  let depth := maxRecDepth.get (← getOptions)
  IO.println s!"begin Meta.isDefEq at depth {depth}"
  let ok ← Meta.isDefEq a b
  IO.println s!"Meta.isDefEq returned {ok}"
