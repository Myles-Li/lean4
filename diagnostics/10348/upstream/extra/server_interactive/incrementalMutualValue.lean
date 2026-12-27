/-! Deleting a trailing definition must preserve which declaration `f` refers to. -/

mutual
  def f : Nat := g
  def g : Nat := 1
  def h : Nat := 2
  def k : Nat := 3
--^ collectDiagnostics
--^ delete: "def k : Nat := 3"
--^ collectDiagnostics
end
#print f
#reduce f
