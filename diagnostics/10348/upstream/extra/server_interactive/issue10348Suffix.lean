module

/-! #10348. Check the changed header and the visibility of `LocalT` after the block. -/

abbrev LocalT := Nat
mutual
  def f : Nat := 0
  def g : LocalT := 1
--^ sync
--^ insert: "public "
--^ collectDiagnostics
end
#check LocalT

-- RESET
module
/-! Removing `public` must allow both uses of `LocalT`. -/

abbrev LocalT := Nat
mutual
  def f : Nat := 0
  public def g : LocalT := 1
--^ sync
--^ delete: "public "
--^ collectDiagnostics
end
#check LocalT
