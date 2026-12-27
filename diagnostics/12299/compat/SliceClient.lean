-- SPDX-License-Identifier: MIT
import ArraySlice
import DirectSlices

open scoped ArraySlice DirectSlices

-- Each branch closes its goal or fails. Keep this choice local to this file.
local macro "close_slice" : tactic =>
  `(tactic| first | simp_array_slices | simp_via_list)

namespace SliceClient

variable {α : Type u} (xs : Array α) (i j : Nat) (l : List α)

example : ((xs.take (xs.size - 1)).drop i).toList = xs.pop.toList.drop i := by close_slice
example : (xs.drop i).toList.reverse.dropLast = (xs.toList.drop i).tail.reverse := by close_slice
example : ((xs.drop i).take j).size = ((xs.toList.drop i).take j).length := by close_slice

section
private theorem trimOne {ys : List α} :
    ys.take (ys.length - 1) = ys.dropLast := List.dropLast_eq_take.symm
attribute [local simp] trimOne
example : (xs.drop i).toList ++ l.dropLast = xs.toList.drop i ++ l.take (l.length - 1) := by
  close_slice
end

section
private theorem window {a : Array α} {k : Nat} :
    (a.toList.drop k).take k = ((a.drop k).take k).toList := by
  rw [ArraySlice.toList_take_eq_take, ArraySlice.toList_drop_eq_drop]
attribute [local simp] window
example : ((xs.drop i).take i).toList.length = min i (xs.size - i) := by close_slice
end

end SliceClient
