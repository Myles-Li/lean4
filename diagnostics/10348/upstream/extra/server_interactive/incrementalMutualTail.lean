module

/-! #8223 and #9858. Removing the last definition must preserve references to `g`. -/

mutual
  def f : Nat := g
  def g : Nat := 1
  def h : Nat := 2
--^ sync
--^ delete: "def h : Nat := 2"
--^ collectDiagnostics
end

-- RESET
module
/-! Removing a referenced definition must report the missing name. -/

mutual
  def f : Nat := h
  def g : Nat := 1
  def h : Nat := 2
--^ sync
--^ delete: "def h : Nat := 2"
--^ collectDiagnostics
end
