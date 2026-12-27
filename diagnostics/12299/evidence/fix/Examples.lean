module
import ArraySlice

/-! Opt-in uses for leanprover/lean4#12299 on stock Lean. -/

open scoped ArraySlice

variable {α : Type u} (xs ys : Array α) (i j : Nat)

-- To rewrite a hypothesis, choose just the desired conversions.
example (P : List α → Prop) (h : P (xs.drop i).toList) : P (xs.toList.drop i) := by
  simp only [↓ ArraySlice.toList_drop_eq_drop] at h
  guard_hyp h :ₛ P (xs.toList.drop i)
  exact h

example (P : List α → Prop) (h : P ((xs.drop i).take j).toList) :
    P ((xs.toList.drop i).take j) := by
  simp only [↓ ArraySlice.toList_take_eq_take, ↓ ArraySlice.toList_drop_eq_drop] at h
  guard_hyp h :ₛ P ((xs.toList.drop i).take j)
  exact h

-- To close a goal, try the scoped tactic.
example : ((xs.drop i).take j).toList = (xs.toList.drop i).take j := by simp_array_slices
example : (xs.drop i).toList.toArray = xs.drop i := by simp_array_slices
example : ((xs.take i).take j).toList = (xs.extract 0 (min j i)).toList := by simp_array_slices
example : ((xs.take (xs.size - 1)).drop i).toList = xs.pop.toList.drop i := by simp_array_slices
example : ((xs ++ ys).take i).toList = (xs.toList ++ ys.toList).take i := by simp_array_slices
