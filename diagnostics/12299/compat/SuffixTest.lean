module

/-! Regression for the redundant suffix length in leanprover/lean4#12299. -/

variable {α : Type u} (xs : Array α) (i j : Nat)

example (P : List α → Prop) (h : P (xs.drop i).toList) : P (xs.toList.drop i) := by
  simp at h
  guard_hyp h :ₛ P (xs.toList.drop i)
  exact h

example : (xs.drop i).toList = (xs.toList.drop i).take (xs.size - i) := by simp
example : (xs.extract i xs.size).toList = xs.toList.drop i := by simp
example : (xs.take (xs.size - 1)).toList = xs.pop.toList := by simp
example : (xs.take (xs.size + 1)).toList = xs.toList := by simp
example : ((xs.take i).take j).toList = (xs.extract 0 (min j i)).toList := by simp
example : (xs.extract i j).toList = (xs.toList.drop i).take (j - i) := by simp
example : (xs.drop i).size = xs.size - i := by simp
example : (xs.drop i).toList.length = xs.size - i := by simp
