module
import Lean
import all Lean.Shell

/- Use the same Lean frontend, JSON renderer and input mode in both builds.
   LEAN_NUM_THREADS=1 controls the process task manager. -/
public unsafe def main (args : List String) : IO UInt32 := do
  let [sysroot] := args | throw (IO.userError "expected Lean sysroot")
  Lean.initSearchPath sysroot
  Lean.enableInitializersExecution
  Lean.shellMain [] { useStdin := true, numThreads := 1, jsonOutput := true }
