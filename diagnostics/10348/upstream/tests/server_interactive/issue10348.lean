module

/-! #10348. Making `g` public must hide `LocalT` in the unchanged header of `f`. -/

abbrev LocalT := Nat
mutual
  def f : LocalT := 0
  def g : Nat := 1
--^ collectDiagnostics
--^ insert: "public "
--^ collectDiagnostics
end

-- RESET
module
/-! Removing `public` from `g` must make `LocalT` visible again. -/

abbrev LocalT := Nat
mutual
  def f : LocalT := 0
  public def g : Nat := 1
--^ collectDiagnostics
--^ delete: "public "
--^ collectDiagnostics
end
