-- SPDX-License-Identifier: MIT
-- Additional phase experiments for the seven legacy tests in Checks.lean.
import Init
set_option autoImplicit false
namespace Review12299
universe u
variable {α : Type u} {xs : Array α} {l : List α} {i : Nat}
theorem d : (xs.drop i).toList = xs.toList.drop i := by
  simp only [Array.drop_eq_extract, Array.toList_extract, List.extract_eq_take_drop]
  exact List.take_of_length_le (by simp)
theorem t : (xs.take i).toList = xs.toList.take i := by simp
theorem a : (xs.toList.drop i).take (xs.size - i) = xs.toList.drop i :=
  List.take_of_length_le (by simp)
theorem b : (l.drop i).take (l.length - i) = l.drop i :=
  List.take_of_length_le (by simp)
theorem c {n : Nat} (h : n = l.length) :
    (l.drop i).take (n - i) = l.drop i :=
  List.take_of_length_le (by simp [h])
end Review12299
open Review12299
attribute [local simp ↓] d t
