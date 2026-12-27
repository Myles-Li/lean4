-- SPDX-License-Identifier: MIT
-- Matched native frontend, following the driver approach in diagnostics/17527.
module
import Lean
import all Lean.Shell

public unsafe def main (args : List String) : IO UInt32 := do
  let root :: file :: c :: options := args | throw (IO.userError "root file C-or-dash options")
  Lean.initSearchPath root
  Lean.enableInitializersExecution
  let opts ← options.foldlM Lean.setConfigOption {}
  Lean.shellMain [file] { leanOpts := opts, numThreads := 1
                          cFileName? := if c == "-" then none else some ⟨c⟩ }
