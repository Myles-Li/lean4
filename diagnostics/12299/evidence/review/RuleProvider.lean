-- SPDX-License-Identifier: MIT
module
prelude
public import Init.Data.Array.Lemmas
import Init.Data.List.TakeDrop

-- The consumer must not acquire the list rules by importing this module.
public section
namespace Boundary

theorem nested {xs : Array α} {i j k : Nat} :
    ((xs.extract i j).take k).toList = (xs.extract i j).toList.take k :=
  Array.toList_extract

theorem suffix {xs : Array α} {i : Nat} :
    (xs.drop i).toList = xs.toList.drop i :=
  Array.toList_extract.trans List.drop_eq_extract.symm

theorem trim {xs : Array α} {i : Nat} :
    (xs.toList.drop i).take (xs.size - i) = xs.toList.drop i :=
  List.take_of_length_le (by simp)

end Boundary
