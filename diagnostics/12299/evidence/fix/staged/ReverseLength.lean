module
import ArraySlice

/-! Check a local reverse rule under a length projection (#12299). -/

open scoped ArraySlice
variable {α : Type u}

theorem window {xs : Array α} {i : Nat} :
    (xs.toList.drop i).take i = ((xs.drop i).take i).toList := by
  rw [ArraySlice.toList_take_eq_take, ArraySlice.toList_drop_eq_drop]

example (xs : Array α) (i : Nat) :
    ((xs.drop i).take i).toList.length = min i (xs.size - i) := by simp_array_slices

attribute [local simp] window

example (xs : Array α) (i : Nat) :
    ((xs.drop i).take i).toList.length = min i (xs.size - i) := by simp_array_slices
