-- Two-line reproducer by cmlsharp, https://github.com/leanprover/lean4/issues/12299
example : (Array.drop as n).toList = List.take (as.size - n) (List.drop n as.toList) := by
  simp
