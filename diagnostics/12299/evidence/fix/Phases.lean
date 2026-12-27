/-! Rewrite traces for the patched library (#12299). -/
#print axioms Array.toList_take_extract
#print axioms Array.toList_drop_eq_drop
#print axioms Array.take_size_sub_drop_toList

variable {α : Type u} (xs : Array α) (i j : Nat)
set_option trace.Meta.Tactic.simp.rewrite true

example : ((xs.take i).take j).toList = (xs.toList.take i).take j := by simp
example : ((xs.drop i).take j).toList = (xs.toList.drop i).take j := by simp
example : (xs.take (xs.size - 1)).toList = xs.pop.toList := by simp
example : (xs.drop i).toList = (xs.toList.drop i).take (xs.size - i) := by simp
