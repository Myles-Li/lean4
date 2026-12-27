module
import Lean
import all Lean.Shell

public unsafe def main (args : List String) : IO UInt32 := do
  let root :: files := args | throw (IO.userError "expected a sysroot")
  Lean.initSearchPath root
  Lean.enableInitializersExecution
  match files with
  | [] => Lean.shellMain [] { useStdin := true, numThreads := 1, jsonOutput := true }
  | [file, out] => Lean.shellMain [file] {
      oleanFileName? := some out, numThreads := 1, jsonOutput := true }
  | _ => throw (IO.userError "expected a sysroot and optionally input and output")
