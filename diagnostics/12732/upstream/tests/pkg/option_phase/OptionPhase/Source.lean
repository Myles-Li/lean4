module
public import Lean

public meta register_option phaseVisible : Bool := { defValue := false }
public register_option phaseRuntime : Bool := { defValue := false }
public initialize storedPhase : Nat ← do
  let _ ← Lean.getOptionDecl `phaseRuntime
  pure 37
