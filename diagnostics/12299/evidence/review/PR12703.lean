-- SPDX-License-Identifier: MIT
-- Selected compatibility probes and applications of datokrat's PR #12703.
-- Each label starts a standalone test under the same prelude.
import Init
set_option autoImplicit false
universe u
variable {α : Type u} (xs : Array α) (l : List α) (i j k m : Nat)

-- CASE old-array-drop
example : xs.drop i = xs.extract i xs.size := by simp

-- CASE old-array-take
example : xs.take i = xs.extract 0 i := by simp

-- CASE old-list-expansion
example : l.extract i j = (l.drop i).take (j - i) := by simp

-- CASE old-array-expansion
example : (xs.extract i j).toList = (xs.toList.drop i).take (j - i) := by simp

-- CASE old-stop-size
example : (xs.extract i xs.size).toList = (xs.drop i).toList := by simp

-- CASE old-predicate
example (P : List α → Prop) (h : P ((l.drop i).take (j - i))) :
    P (l.extract i j) := by simpa using h

-- CASE slice-take-after
example : (l.extract i j).take k = l.extract i (min (i + k) j) := by simp

-- CASE slice-drop-after
example : (l.extract i j).drop k = l.extract (i + k) j := by simp

-- CASE slice-take-before
example : (l.take i).extract j k = l.extract j (min k i) := by simp

-- CASE slice-drop-before
example : (l.drop i).extract j k = l.extract (i + j) (i + k) := by simp

-- CASE slice-nested
example : (l.extract i j).extract k m = l.extract (i + k) (min (i + m) j) := by simp

-- CASE slice-adjacent
example : l.extract i j ++ l.extract j k = l.extract (min i j) (max j k) := by simp

-- CASE slice-length
example : (l.extract i j).length = min j l.length - i := by simp

-- CASE slice-map
example (f : α → α) : (l.extract i j).map f = (l.map f).extract i j := by simp

-- CASE array-double-drop
example : (xs.drop i).drop j = xs.drop (i+j) := by simp

-- CASE array-index
example : (xs.drop i)[j]? = xs[i+j]? := by simp

-- CASE array-round-trip
example : (xs.drop i).toList.toArray = xs.drop i := by simp

-- CASE array-mixed-round-trip
example : ((xs.drop i).take j).toList.toArray = (xs.drop i).take j := by simp

-- CASE array-from-list
example : (l.drop i).toArray = l.toArray.drop i := by simp

-- CASE array-rejoin
example : xs.take i ++ xs.drop i = xs := by simp

-- CASE control-extract
example : (xs.extract i j).toList = xs.toList.extract i j := by simp

-- CASE control-drop-explicit
example : xs.drop i = xs.extract i xs.size := by rw [Array.drop_eq_extract]

-- CASE control-take-explicit
example : xs.take i = xs.extract 0 i := by rw [Array.take_eq_extract]

-- CASE control-list-explicit
example : l.extract i j = (l.drop i).take (j - i) := by rw [List.extract_eq_take_drop]
