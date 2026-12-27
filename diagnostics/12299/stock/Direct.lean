-- SPDX-License-Identifier: MIT
-- Independent probes for #12299. Some examples should fail on each build.
import Init
variable {α : Type u} (xs : Array α) (l : List α) (i j k : Nat) (P : List α → Prop)

example (h : P (xs.drop i).toList) : P (xs.toList.drop i) := by -- short
  simp at h
  guard_hyp h :ₛ P (xs.toList.drop i)
  exact h

example : (xs.drop i).toList = (xs.toList.drop i).take (xs.size - i) := by simp -- long
example : ((xs.drop i).take j).toList = (xs.toList.drop i).take j := by simp -- mixed
example : ((xs.drop i).take j).toList =
    (xs.extract i (min (i + j) xs.size)).toList := by simp -- fused
example : ((xs.drop i).take j).toList =
    (xs.toList.drop i).take (min (i + j) xs.size - i) := by simp -- expanded
example : ((xs.drop i).drop j).toList = xs.toList.drop (i + j) := by simp -- double
example : (l.toArray.drop i).toList = (l.drop i).take (l.length - i) := by simp -- list
example : ((xs.toList.drop i).take (xs.size - i)).drop (xs.size - i) = [] := by simp -- all
example : (l.extract i j).drop k = l.extract (i + k) j := by simp -- compose
example : l.extract i j = (l.drop i).take (j - i) := by simp -- expand

example (h : P (xs.toList.drop i)) : P (xs.drop i).toList := by -- follow
  simp
  rw [List.take_of_length_le (by simp)]
  exact h

example : ((xs.drop i).take j).toList =
    (xs.extract i (min (i + j) xs.size)).toList := by -- explicit
  simp only [Array.take_eq_extract, Array.drop_eq_extract, Array.extract_extract, Nat.add_zero]

example : min (min (i + j) xs.size - i) (xs.size - i) = min j (xs.size - i) := by omega -- min
example : xs.size ≤ i + (xs.size - i) := by omega -- bound
#check true
