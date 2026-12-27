module

/-!
Local proof aid for leanprover/lean4#12299. Importing this file adds no simp attributes.
Use `open scoped ArraySlice` to make `simp_array_slices` available.
The tactic attempts to close the goal. It makes no partial change on failure.
The drop equation also appears as `Array.toList_drop` in Batteries.
-/

public section

namespace ArraySlice

theorem toList_take_extract {xs : Array α} {i j k : Nat} :
    ((xs.extract i j).take k).toList = (xs.extract i j).toList.take k :=
  Array.toList_extract

theorem toList_take_eq_take {xs : Array α} {i : Nat} :
    (xs.take i).toList = xs.toList.take i :=
  Array.toList_extract

theorem toList_drop_eq_drop {xs : Array α} {i : Nat} :
    (xs.drop i).toList = xs.toList.drop i :=
  Array.toList_extract.trans List.drop_eq_extract.symm

theorem take_size_sub_drop_toList {xs : Array α} {i : Nat} :
    (xs.toList.drop i).take (xs.size - i) = xs.toList.drop i :=
  List.take_of_length_le (by simp)

-- Keep these conversions separate from user rules pointing in the other direction.
-- A nested-only take also leaves standalone prefixes available to the array rules.
scoped macro "simp_array_slices" : tactic =>
  `(tactic| solve
    | simp only [↓ Array.toArray_toList, ↓ ArraySlice.toList_take_eq_take,
                 ↓ ArraySlice.toList_drop_eq_drop, ↓ ArraySlice.take_size_sub_drop_toList,
                 List.drop_drop, List.length_take, List.length_drop, Array.length_toList] <;> simp
    | simp
    | simp only [↓ ArraySlice.toList_take_extract, ↓ ArraySlice.toList_drop_eq_drop,
                 ↓ ArraySlice.take_size_sub_drop_toList] <;> simp)

end ArraySlice
