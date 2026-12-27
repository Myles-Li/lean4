import Init
set_option linter.unusedVariables false
variable {α : Type u} (a b : Array α) (x : α) (l : List α) (f : α → α)
variable (i j k m n : Nat)
namespace SliceProbe
universe u
variable {α : Type u} {xs : Array α} {l : List α} {i : Nat}
theorem d : (xs.drop i).toList = xs.toList.drop i := by
  simp only [Array.drop_eq_extract, Array.toList_extract, List.extract_eq_take_drop]
  exact List.take_of_length_le (by simp)
theorem t : (xs.take i).toList = xs.toList.take i := by simp
theorem trim : (xs.toList.drop i).take (xs.size - i) = xs.toList.drop i :=
  List.take_of_length_le (by simp)

theorem nested {j k : Nat} :
    ((xs.extract i j).take k).toList = (xs.extract i j).toList.take k :=
  Array.toList_extract
theorem bound {n : Nat} (h : xs.size ≤ n) :
    xs.toList.take n = xs.toList := List.take_of_length_le h
theorem popEq :
    xs.toList.take (xs.size - 1) = xs.toList.dropLast := List.dropLast_eq_take.symm
end SliceProbe
attribute [local simp ↓ ] SliceProbe.d SliceProbe.t SliceProbe.trim SliceProbe.bound SliceProbe.popEq
example : (a.drop i).toList = ((List.take (a.size - i) (List.drop i a.toList))) := by simp
example : (a.take i).toList = ((List.take i a.toList)) := by simp
example : ((a.drop i).drop j).toList = ((List.take (min (i + (a.size - i)) a.size - (i + j)) (List.drop (i + j) a.toList))) := by simp
example : ((a.drop i).take j).toList = ((List.take (min (i + j) a.size - i) (List.drop i a.toList))) := by simp
example : ((a.take i).drop j).toList = ((List.take (min i a.size - j) (List.drop j a.toList))) := by simp
example : ((a.take i).take j).toList = ((List.take (min j i) a.toList)) := by simp
example : (((a.drop i).drop j).drop k).toList = ((List.take (min (i + j + (min (i + (a.size - i)) a.size - (i + j))) (min (i + (a.size - i)) a.size) - (i + j + k)) (List.drop (i + j + k) a.toList))) := by simp
example : (((a.drop i).drop j).take k).toList = ((List.take (min (i + j + k) (min (i + (a.size - i)) a.size) - (i + j)) (List.drop (i + j) a.toList))) := by simp
example : (((a.drop i).take j).drop k).toList = ((List.take (min (i + (min (i + j) a.size - i)) (min (i + j) a.size) - (i + k)) (List.drop (i + k) a.toList))) := by simp
example : (((a.drop i).take j).take k).toList = ((List.take (min (i + k) (min (i + j) a.size) - i) (List.drop i a.toList))) := by simp
example : (((a.take i).drop j).drop k).toList = ((List.take (min (j + (min i a.size - j)) (min i a.size) - (j + k)) (List.drop (j + k) a.toList))) := by simp
example : (((a.take i).drop j).take k).toList = ((List.take (min (j + k) (min i a.size) - j) (List.drop j a.toList))) := by simp
example : (((a.take i).take j).drop k).toList = ((List.take (min j (min i (min a.size (min j i))) - k) (List.drop k a.toList))) := by simp
example : (((a.take i).take j).take k).toList = ((List.take (min k (min j i)) a.toList)) := by simp
example : ((((a.drop i).drop j).drop k).drop m).toList = ((List.take (min (i + j + k + (min (i + j + (min (i + (a.size - i)) a.size - (i + j))) (min (i + (a.size - i)) a.size) - (i + j + k))) (min (i + j + (min (i + (a.size - i)) a.size - (i + j))) (min (i + (a.size - i)) a.size)) - (i + j + k + m)) (List.drop (i + j + k + m) a.toList))) := by simp
example : ((((a.drop i).drop j).drop k).take m).toList = ((List.take (min (i + j + k + m) (min (i + j + (min (i + (a.size - i)) a.size - (i + j))) (min (i + (a.size - i)) a.size)) - (i + j + k)) (List.drop (i + j + k) a.toList))) := by simp
example : ((((a.drop i).drop j).take k).drop m).toList = ((List.take (min (i + j + (min (i + j + k) (min (i + (a.size - i)) a.size) - (i + j))) (min (i + j + k) (min (i + (a.size - i)) a.size)) - (i + j + m)) (List.drop (i + j + m) a.toList))) := by simp
example : ((((a.drop i).drop j).take k).take m).toList = ((List.take (min (i + j + m) (min (i + j + k) (min (i + (a.size - i)) a.size)) - (i + j)) (List.drop (i + j) a.toList))) := by simp
example : ((((a.drop i).take j).drop k).drop m).toList = ((List.take (min (i + k + (min (i + (min (i + j) a.size - i)) (min (i + j) a.size) - (i + k))) (min (i + (min (i + j) a.size - i)) (min (i + j) a.size)) - (i + k + m)) (List.drop (i + k + m) a.toList))) := by simp
example : ((((a.drop i).take j).drop k).take m).toList = ((List.take (min (i + k + m) (min (i + (min (i + j) a.size - i)) (min (i + j) a.size)) - (i + k)) (List.drop (i + k) a.toList))) := by simp
example : ((((a.drop i).take j).take k).drop m).toList = ((List.take (min (i + (min (i + k) (min (i + j) a.size) - i)) (min (i + k) (min (i + j) a.size)) - (i + m)) (List.drop (i + m) a.toList))) := by simp
example : ((((a.drop i).take j).take k).take m).toList = ((List.take (min (i + m) (min (i + k) (min (i + j) a.size)) - i) (List.drop i a.toList))) := by simp
example : ((((a.take i).drop j).drop k).drop m).toList = ((List.take (min (j + k + (min (j + (min i a.size - j)) (min i a.size) - (j + k))) (min (j + (min i a.size - j)) (min i a.size)) - (j + k + m)) (List.drop (j + k + m) a.toList))) := by simp
example : ((((a.take i).drop j).drop k).take m).toList = ((List.take (min (j + k + m) (min (j + (min i a.size - j)) (min i a.size)) - (j + k)) (List.drop (j + k) a.toList))) := by simp
example : ((((a.take i).drop j).take k).drop m).toList = ((List.take (min (j + (min (j + k) (min i a.size) - j)) (min (j + k) (min i a.size)) - (j + m)) (List.drop (j + m) a.toList))) := by simp
example : ((((a.take i).drop j).take k).take m).toList = ((List.take (min (j + m) (min (j + k) (min i a.size)) - j) (List.drop j a.toList))) := by simp
example : ((((a.take i).take j).drop k).drop m).toList = ((List.take (min (k + (min j (min i (min a.size (min j (min i a.size)))) - k)) (min j (min i (min a.size (min j i)))) - (k + m)) (List.drop (k + m) a.toList))) := by simp
example : ((((a.take i).take j).drop k).take m).toList = ((List.take (min (k + m) (min j (min i (min a.size (min j i)))) - k) (List.drop k a.toList))) := by simp
example : ((((a.take i).take j).take k).drop m).toList = ((List.take (min k (min j (min i (min a.size (min k (min j i))))) - m) (List.drop m a.toList))) := by simp
example : ((((a.take i).take j).take k).take m).toList = ((List.take (min m (min k (min j i))) a.toList)) := by simp
example : (((((a.drop i).drop j).drop k).drop m).drop n).toList = ((List.take (min (i + j + k + m + (min (i + j + k + (min (i + j + (min (i + (a.size - i)) a.size - (i + j))) (min (i + (a.size - i)) a.size) - (i + j + k))) (min (i + j + (min (i + (a.size - i)) a.size - (i + j))) (min (i + (a.size - i)) a.size)) - (i + j + k + m))) (min (i + j + k + (min (i + j + (min (i + (a.size - i)) a.size - (i + j))) (min (i + (a.size - i)) a.size) - (i + j + k))) (min (i + j + (min (i + (a.size - i)) a.size - (i + j))) (min (i + (a.size - i)) a.size))) - (i + j + k + m + n)) (List.drop (i + j + k + m + n) a.toList))) := by simp
example : (((((a.drop i).drop j).drop k).drop m).take n).toList = ((List.take (min (i + j + k + m + n) (min (i + j + k + (min (i + j + (min (i + (a.size - i)) a.size - (i + j))) (min (i + (a.size - i)) a.size) - (i + j + k))) (min (i + j + (min (i + (a.size - i)) a.size - (i + j))) (min (i + (a.size - i)) a.size))) - (i + j + k + m)) (List.drop (i + j + k + m) a.toList))) := by simp
example : (((((a.drop i).drop j).drop k).take m).drop n).toList = ((List.take (min (i + j + k + (min (i + j + k + m) (min (i + j + (min (i + (a.size - i)) a.size - (i + j))) (min (i + (a.size - i)) a.size)) - (i + j + k))) (min (i + j + k + m) (min (i + j + (min (i + (a.size - i)) a.size - (i + j))) (min (i + (a.size - i)) a.size))) - (i + j + k + n)) (List.drop (i + j + k + n) a.toList))) := by simp
example : (((((a.drop i).drop j).drop k).take m).take n).toList = ((List.take (min (i + j + k + n) (min (i + j + k + m) (min (i + j + (min (i + (a.size - i)) a.size - (i + j))) (min (i + (a.size - i)) a.size))) - (i + j + k)) (List.drop (i + j + k) a.toList))) := by simp
example : (((((a.drop i).drop j).take k).drop m).drop n).toList = ((List.take (min (i + j + m + (min (i + j + (min (i + j + k) (min (i + (a.size - i)) a.size) - (i + j))) (min (i + j + k) (min (i + (a.size - i)) a.size)) - (i + j + m))) (min (i + j + (min (i + j + k) (min (i + (a.size - i)) a.size) - (i + j))) (min (i + j + k) (min (i + (a.size - i)) a.size))) - (i + j + m + n)) (List.drop (i + j + m + n) a.toList))) := by simp
example : (((((a.drop i).drop j).take k).drop m).take n).toList = ((List.take (min (i + j + m + n) (min (i + j + (min (i + j + k) (min (i + (a.size - i)) a.size) - (i + j))) (min (i + j + k) (min (i + (a.size - i)) a.size))) - (i + j + m)) (List.drop (i + j + m) a.toList))) := by simp
example : (((((a.drop i).drop j).take k).take m).drop n).toList = ((List.take (min (i + j + (min (i + j + m) (min (i + j + k) (min (i + (a.size - i)) a.size)) - (i + j))) (min (i + j + m) (min (i + j + k) (min (i + (a.size - i)) a.size))) - (i + j + n)) (List.drop (i + j + n) a.toList))) := by simp
example : (((((a.drop i).drop j).take k).take m).take n).toList = ((List.take (min (i + j + n) (min (i + j + m) (min (i + j + k) (min (i + (a.size - i)) a.size))) - (i + j)) (List.drop (i + j) a.toList))) := by simp
example : (((((a.drop i).take j).drop k).drop m).drop n).toList = ((List.take (min (i + k + m + (min (i + k + (min (i + (min (i + j) a.size - i)) (min (i + j) a.size) - (i + k))) (min (i + (min (i + j) a.size - i)) (min (i + j) a.size)) - (i + k + m))) (min (i + k + (min (i + (min (i + j) a.size - i)) (min (i + j) a.size) - (i + k))) (min (i + (min (i + j) a.size - i)) (min (i + j) a.size))) - (i + k + m + n)) (List.drop (i + k + m + n) a.toList))) := by simp
example : (((((a.drop i).take j).drop k).drop m).take n).toList = ((List.take (min (i + k + m + n) (min (i + k + (min (i + (min (i + j) a.size - i)) (min (i + j) a.size) - (i + k))) (min (i + (min (i + j) a.size - i)) (min (i + j) a.size))) - (i + k + m)) (List.drop (i + k + m) a.toList))) := by simp
example : (((((a.drop i).take j).drop k).take m).drop n).toList = ((List.take (min (i + k + (min (i + k + m) (min (i + (min (i + j) a.size - i)) (min (i + j) a.size)) - (i + k))) (min (i + k + m) (min (i + (min (i + j) a.size - i)) (min (i + j) a.size))) - (i + k + n)) (List.drop (i + k + n) a.toList))) := by simp
example : (((((a.drop i).take j).drop k).take m).take n).toList = ((List.take (min (i + k + n) (min (i + k + m) (min (i + (min (i + j) a.size - i)) (min (i + j) a.size))) - (i + k)) (List.drop (i + k) a.toList))) := by simp
example : (((((a.drop i).take j).take k).drop m).drop n).toList = ((List.take (min (i + m + (min (i + (min (i + k) (min (i + j) a.size) - i)) (min (i + k) (min (i + j) a.size)) - (i + m))) (min (i + (min (i + k) (min (i + j) a.size) - i)) (min (i + k) (min (i + j) a.size))) - (i + m + n)) (List.drop (i + m + n) a.toList))) := by simp
example : (((((a.drop i).take j).take k).drop m).take n).toList = ((List.take (min (i + m + n) (min (i + (min (i + k) (min (i + j) a.size) - i)) (min (i + k) (min (i + j) a.size))) - (i + m)) (List.drop (i + m) a.toList))) := by simp
example : (((((a.drop i).take j).take k).take m).drop n).toList = ((List.take (min (i + (min (i + m) (min (i + k) (min (i + j) a.size)) - i)) (min (i + m) (min (i + k) (min (i + j) a.size))) - (i + n)) (List.drop (i + n) a.toList))) := by simp
example : (((((a.drop i).take j).take k).take m).take n).toList = ((List.take (min (i + n) (min (i + m) (min (i + k) (min (i + j) a.size))) - i) (List.drop i a.toList))) := by simp
example : (((((a.take i).drop j).drop k).drop m).drop n).toList = ((List.take (min (j + k + m + (min (j + k + (min (j + (min i a.size - j)) (min i a.size) - (j + k))) (min (j + (min i a.size - j)) (min i a.size)) - (j + k + m))) (min (j + k + (min (j + (min i a.size - j)) (min i a.size) - (j + k))) (min (j + (min i a.size - j)) (min i a.size))) - (j + k + m + n)) (List.drop (j + k + m + n) a.toList))) := by simp
example : (((((a.take i).drop j).drop k).drop m).take n).toList = ((List.take (min (j + k + m + n) (min (j + k + (min (j + (min i a.size - j)) (min i a.size) - (j + k))) (min (j + (min i a.size - j)) (min i a.size))) - (j + k + m)) (List.drop (j + k + m) a.toList))) := by simp
example : (((((a.take i).drop j).drop k).take m).drop n).toList = ((List.take (min (j + k + (min (j + k + m) (min (j + (min i a.size - j)) (min i a.size)) - (j + k))) (min (j + k + m) (min (j + (min i a.size - j)) (min i a.size))) - (j + k + n)) (List.drop (j + k + n) a.toList))) := by simp
example : (((((a.take i).drop j).drop k).take m).take n).toList = ((List.take (min (j + k + n) (min (j + k + m) (min (j + (min i a.size - j)) (min i a.size))) - (j + k)) (List.drop (j + k) a.toList))) := by simp
example : (((((a.take i).drop j).take k).drop m).drop n).toList = ((List.take (min (j + m + (min (j + (min (j + k) (min i a.size) - j)) (min (j + k) (min i a.size)) - (j + m))) (min (j + (min (j + k) (min i a.size) - j)) (min (j + k) (min i a.size))) - (j + m + n)) (List.drop (j + m + n) a.toList))) := by simp
example : (((((a.take i).drop j).take k).drop m).take n).toList = ((List.take (min (j + m + n) (min (j + (min (j + k) (min i a.size) - j)) (min (j + k) (min i a.size))) - (j + m)) (List.drop (j + m) a.toList))) := by simp
example : (((((a.take i).drop j).take k).take m).drop n).toList = ((List.take (min (j + (min (j + m) (min (j + k) (min i a.size)) - j)) (min (j + m) (min (j + k) (min i a.size))) - (j + n)) (List.drop (j + n) a.toList))) := by simp
example : (((((a.take i).drop j).take k).take m).take n).toList = ((List.take (min (j + n) (min (j + m) (min (j + k) (min i a.size))) - j) (List.drop j a.toList))) := by simp
example : (((((a.take i).take j).drop k).drop m).drop n).toList = ((List.take (min (k + m + (min (k + (min j (min i (min a.size (min j (min i a.size)))) - k)) (min j (min i (min a.size (min j (min i a.size))))) - (k + m))) (min (k + (min j (min i (min a.size (min j (min i a.size)))) - k)) (min j (min i (min a.size (min j i))))) - (k + m + n)) (List.drop (k + m + n) a.toList))) := by simp
example : (((((a.take i).take j).drop k).drop m).take n).toList = ((List.take (min (k + m + n) (min (k + (min j (min i (min a.size (min j (min i a.size)))) - k)) (min j (min i (min a.size (min j i))))) - (k + m)) (List.drop (k + m) a.toList))) := by simp
example : (((((a.take i).take j).drop k).take m).drop n).toList = ((List.take (min (k + (min (k + m) (min j (min i (min a.size (min j (min i a.size))))) - k)) (min (k + m) (min j (min i (min a.size (min j i))))) - (k + n)) (List.drop (k + n) a.toList))) := by simp
example : (((((a.take i).take j).drop k).take m).take n).toList = ((List.take (min (k + n) (min (k + m) (min j (min i (min a.size (min j i))))) - k) (List.drop k a.toList))) := by simp
example : (((((a.take i).take j).take k).drop m).drop n).toList = ((List.take (min (m + (min k (min j (min i (min a.size (min k (min j (min i a.size)))))) - m)) (min k (min j (min i (min a.size (min k (min j i)))))) - (m + n)) (List.drop (m + n) a.toList))) := by simp
example : (((((a.take i).take j).take k).drop m).take n).toList = ((List.take (min (m + n) (min k (min j (min i (min a.size (min k (min j i)))))) - m) (List.drop m a.toList))) := by simp
example : (((((a.take i).take j).take k).take m).drop n).toList = ((List.take (min m (min k (min j (min i (min a.size (min m (min k (min j i))))))) - n) (List.drop n a.toList))) := by simp
example : (((((a.take i).take j).take k).take m).take n).toList = ((List.take (min n (min m (min k (min j i)))) a.toList)) := by simp
example : ((a.push x).drop i).toList = ((List.take (a.size + 1 - i) (List.drop i (a.toList ++ [x])))) := by simp
example : ((a.push x).take i).toList = ((List.take i (a.toList ++ [x]))) := by simp
example : ((a.push x).extract i j).toList = ((List.take (j - i) (List.drop i (a.toList ++ [x])))) := by simp
example : ((a.map f).drop i).toList = ((List.take (a.size - i) (List.drop i (List.map f a.toList)))) := by simp
example : ((a.map f).take i).toList = ((List.take i (List.map f a.toList))) := by simp
example : ((a.map f).extract i j).toList = ((List.take (j - i) (List.drop i (List.map f a.toList)))) := by simp
example : (a.reverse.drop i).toList = ((List.take (a.size - i) (List.drop i a.toList.reverse))) := by simp
example : (a.reverse.take i).toList = ((List.take i a.toList.reverse)) := by simp
example : (a.reverse.extract i j).toList = ((List.take (j - i) (List.drop i a.toList.reverse))) := by simp
example : ((a ++ b).drop i).toList = ((List.take (a.size + b.size - i) (List.drop i a.toList) ++ List.take (b.size - (i - a.size)) (List.drop (i - a.size) b.toList))) := by simp
example : ((a ++ b).take i).toList = ((List.take i a.toList ++ List.take (i - a.size) b.toList)) := by simp
example : ((a ++ b).extract i j).toList = ((List.take (j - i) (List.drop i a.toList) ++ List.take (j - a.size - (i - a.size)) (List.drop (i - a.size) b.toList))) := by simp
example : (l.toArray.drop i).toList = ((List.take (l.length - i) (List.drop i l))) := by simp
example : (l.toArray.take i).toList = ((List.take i l)) := by simp
example : (l.toArray.extract i j).toList = ((List.take (j - i) (List.drop i l))) := by simp
example : (a.pop.drop i).toList = ((List.take (a.size - 1 - i) (List.drop i a.toList.dropLast))) := by simp
example : (a.pop.take i).toList = ((List.take i a.toList.dropLast)) := by simp
example : (a.pop.extract i j).toList = ((List.take (j - i) (List.drop i a.toList.dropLast))) := by simp
example : ((a.extract j k).drop i).toList = ((List.take (min (j + (min k a.size - j)) k - (j + i)) (List.drop (j + i) a.toList))) := by simp
example : ((a.extract j k).take i).toList = ((List.take (min (j + i) k - j) (List.drop j a.toList))) := by simp
example : ((a.extract j k).extract i j).toList = ((List.take (min (j + j) k - (j + i)) (List.drop (j + i) a.toList))) := by simp
example : ((a.drop i).drop j).size = ((min (i + (a.size - i)) a.size - (i + j))) := by simp
example : ((a.drop i).drop j).back? = ((a.extract (i + j) (min (i + (a.size - i)) a.size)).back?) := by simp
example : ((a.drop i).drop j).toList.length = ((min (min (i + (a.size - i)) a.size - (i + j)) (a.size - (i + j)))) := by simp
example : ((a.drop i).drop j).toList.toArray = ((List.take (min (i + (a.size - i)) a.size - (i + j)) (List.drop (i + j) a.toList)).toArray) := by simp
example : ((a.drop i).drop j).toList.reverse = ((List.take (min (i + (a.size - i)) a.size - (i + j)) (List.drop (i + j) a.toList)).reverse) := by simp
example : ((a.drop i).take j).size = ((min (i + j) a.size - i)) := by simp
example : ((a.drop i).take j).back? = ((a.extract i (min (i + j) a.size)).back?) := by simp
example : ((a.drop i).take j).toList.length = ((min (min (i + j) a.size - i) (a.size - i))) := by simp
example : ((a.drop i).take j).toList.toArray = ((List.take (min (i + j) a.size - i) (List.drop i a.toList)).toArray) := by simp
example : ((a.drop i).take j).toList.reverse = ((List.take (min (i + j) a.size - i) (List.drop i a.toList)).reverse) := by simp
example : ((a.take i).drop j).size = ((min i a.size - j)) := by simp
example : ((a.take i).drop j).back? = ((a.extract j (min i a.size)).back?) := by simp
example : ((a.take i).drop j).toList.length = ((min (min i a.size - j) (a.size - j))) := by simp
example : ((a.take i).drop j).toList.toArray = ((List.take (min i a.size - j) (List.drop j a.toList)).toArray) := by simp
example : ((a.take i).drop j).toList.reverse = ((List.take (min i a.size - j) (List.drop j a.toList)).reverse) := by simp
example : ((a.take i).take j).size = ((min j (min i a.size))) := by simp
example : ((a.take i).take j).back? = ((a.extract 0 (min j i)).back?) := by simp
example : ((a.take i).take j).toList.length = ((min j (min i a.size))) := by simp
example : ((a.take i).take j).toList.toArray = ((List.take (min j i) a.toList).toArray) := by simp
example : ((a.take i).take j).toList.reverse = ((List.take (min j i) a.toList).reverse) := by simp
example : (a.drop 0).toList = (a.toList) := by simp
example : (a.drop a.size).toList = ([]) := by simp
example : (a.drop (a.size + 1)).toList = ([]) := by simp
example : (a.drop (a.size - 1)).toList = ((List.take (a.size - (a.size - 1)) (List.drop (a.size - 1) a.toList))) := by simp
example : (a.drop (min a.size i)).toList = ((List.take (a.size - min a.size i) (List.drop (min a.size i) a.toList))) := by simp
example : (a.take 0).toList = ([]) := by simp
example : (a.take a.size).toList = (a.toList) := by simp
example : (a.take (a.size + 1)).toList = (a.toList) := by simp
example : (a.take (a.size - 1)).toList = (a.toList.dropLast) := by simp
example : (a.take (min a.size i)).toList = ((List.take (min a.size i) a.toList)) := by simp
