-- SPDX-License-Identifier: MIT
-- Each section marked with a case ID runs independently under the same prelude.
import Init
set_option autoImplicit false
universe u
variable {α : Type u} (xs : Array α) (i j : Nat) (P : List α → Prop)

-- CASE desired-drop
example (h : P (xs.drop i).toList) : P (xs.toList.drop i) := by
  simp at h
  guard_hyp h :ₛ P (xs.toList.drop i)
  exact h

-- CASE old-drop
example (h : P (xs.drop i).toList) : P ((xs.toList.drop i).take (xs.size - i)) := by
  simp at h
  guard_hyp h :ₛ P ((xs.toList.drop i).take (xs.size - i))
  exact h

-- CASE desired-take
example (h : P (xs.take i).toList) : P (xs.toList.take i) := by
  simp at h
  guard_hyp h :ₛ P (xs.toList.take i)
  exact h

-- CASE desired-outer
example (h : P ((xs.drop i).take j).toList) : P ((xs.toList.drop i).take j) := by
  simp at h
  guard_hyp h :ₛ P ((xs.toList.drop i).take j)
  exact h

-- CASE old-then-rw
example (h : P (xs.toList.drop i)) : P (xs.drop i).toList := by
  simp
  rw [List.take_of_length_le (by simp)]
  exact h

-- CASE old-then-rw-pinned
example (h : P (xs.toList.drop i)) : P (xs.drop i).toList := by
  simp only [Array.drop_eq_extract, Array.toList_extract, List.extract_eq_take_drop]
  rw [List.take_of_length_le (by simp)]
  exact h

-- CASE legacy-nested-drop
example : ((xs.drop i).drop j).toList =
    ((xs.drop i).toList.drop j).take ((xs.drop i).size - j) := by simp

-- CASE legacy-nested-take
example : ((xs.take i).drop j).toList =
    ((xs.take i).toList.drop j).take ((xs.take i).size - j) := by simp

-- CASE legacy-push
example (a : α) : ((xs.push a).drop i).toList =
    ((xs.push a).toList.drop i).take ((xs.push a).size - i) := by simp

-- CASE legacy-list
example (l : List α) : (l.toArray.drop i).toList =
    (l.drop i).take (l.length - i) := by simp

-- CASE legacy-extract
example : ((xs.extract i j).drop j).toList =
    ((xs.extract i j).toList.drop j).take ((xs.extract i j).size - j) := by simp

-- CASE legacy-map
example (f : α → α) : ((xs.map f).drop i).toList =
    ((xs.map f).toList.drop i).take ((xs.map f).size - i) := by simp

-- CASE legacy-append
example (ys : Array α) : ((xs ++ ys).drop i).toList =
    ((xs ++ ys).toList.drop i).take ((xs ++ ys).size - i) := by simp

-- CASE invalid-interval
example : (xs.extract i j).toList = xs.toList.drop i := by simp

-- CASE interval-counterexample
example : (#[7].extract 0 0).toList ≠ [7].drop 0 := by decide

-- CASE size
example : (xs.drop i).size = xs.size - i := by simp
