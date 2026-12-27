module

/-! A later declaration named `α` prevents auto-binding `α` in an earlier header. -/

mutual
  def f (x : α) : α := x
  def β : Nat := 1
    --^ sync
    --^ change: "β" "α"
    --^ collectDiagnostics
end

-- RESET
module
/-! A rename can also make the earlier auto-bound parameter available again. -/

mutual
  def f (x : α) : α := x
  def α : Nat := 1
    --^ sync
    --^ change: "α" "β"
    --^ collectDiagnostics
end
