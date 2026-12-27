module
import Lean
import all Lean.Shell

/-! Native worker for comparing single-module changes behind an unmodified Lean watchdog. -/
public unsafe def main (args : List String) : IO UInt32 := do
  Lean.initSearchPath (← Lean.getBuildDir)
  Lean.enableInitializersExecution
  let "--worker" :: rest := args | throw <| IO.userError "expected --worker"
  let mut opts : Lean.ShellOptions := { component := .worker }
  for arg in rest.dropLast do
    unless arg.startsWith "-D" || arg.startsWith "-j" do
      throw <| IO.userError s!"unsupported worker option {arg}"
    match ← (opts.process (if arg.startsWith "-D" then 'D' else 'j') (some (arg.drop 2).copy)).toBaseIO with
    | .ok updated => opts := updated
    | .error code => return code
  Lean.shellMain rest opts
