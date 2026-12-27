-- SPDX-License-Identifier: MIT
-- A manual bridge from nested slices to a single interval.
import SliceProof

namespace Slice12299

universe u

structure Window where
  lo : Nat
  hi : Nat

def advance (w : Window) : Op → Window
  | .drop i => ⟨w.lo + i, w.hi⟩
  | .take j => ⟨w.lo, min (w.lo + j) w.hi⟩
  | .extract i j => ⟨w.lo + i, min (w.lo + j) w.hi⟩

def span (n : Nat) (ops : List Op) : Window := ops.foldl advance ⟨0, n⟩

def FusionClaim : Prop :=
  ∀ (α : Type u) (xs : Array α) (ops : List Op),
    let w := span xs.size ops
    let ys := ops.foldl onArray xs
    w.hi ≤ xs.size ∧
    ys = xs.extract w.lo w.hi ∧
    ys.size = w.hi - w.lo ∧
    ys.toList = (xs.toList.drop w.lo).take (w.hi - w.lo) ∧
    (ys.toList = xs.toList.drop w.lo ↔ w.hi = xs.size ∨ xs.size ≤ w.lo) ∧
    ∀ k : Nat, ys[k]? = if k < w.hi - w.lo then xs[w.lo + k]? else none

/- Proofs -/

variable {α : Type u}

/- Same identity as List.drop_take, proved directly for a smaller export. -/
private theorem dropTake (xs : List α) (i j : Nat) :
    (xs.take j).drop i = (xs.drop i).take (j - i) := by
  induction i generalizing xs j with
  | zero => rw [List.drop_zero, List.drop_zero, Nat.sub_zero]
  | succ i ih =>
    cases j with
    | zero => rw [List.take_zero, List.drop_nil, Nat.zero_sub, List.take_zero]
    | succ j =>
      cases xs with
      | nil => rw [List.take_nil, List.drop_nil, List.take_nil]
      | cons x xs =>
        rw [List.take_succ_cons, List.drop_succ_cons, List.drop_succ_cons,
          Nat.succ_sub_succ_eq_sub, ih]

theorem compose (xs : Array α) (w : Window) (o : Op) :
    onArray (xs.extract w.lo w.hi) o = xs.extract (advance w o).lo (advance w o).hi := by
  apply Array.toList_inj.mp
  rw [commute, asExtract, asExtract]
  cases o with
  | drop i =>
    dsimp only [onList, advance]
    rw [dropTake, List.drop_drop, Nat.sub_sub]
  | take j =>
    dsimp only [onList, advance]
    rw [List.take_take, ← Nat.sub_min_sub_right, Nat.add_sub_cancel_left]
  | extract i j =>
    dsimp only [onList, advance, List.extract]
    rw [dropTake, List.drop_drop, List.take_take, Nat.sub_sub, ← Nat.sub_min_sub_right,
      Nat.add_sub_add_left]

theorem accumulate (xs : Array α) (ops : List Op) (w : Window) :
    (ops.foldl advance w).hi ≤ w.hi ∧
    ops.foldl onArray (xs.extract w.lo w.hi) =
      xs.extract (ops.foldl advance w).lo (ops.foldl advance w).hi := by
  induction ops generalizing w with
  | nil => exact ⟨Nat.le_refl _, rfl⟩
  | cons o ops ih =>
    have bound : (advance w o).hi ≤ w.hi := by
      cases o with
      | drop _ => exact Nat.le_refl _
      | _ => exact Nat.min_le_right _ _
    rw [List.foldl_cons, List.foldl_cons, compose]
    exact ⟨Nat.le_trans (ih _).1 bound, (ih _).2⟩

theorem fused : FusionClaim.{u} := by
  intro α xs ops w ys
  have whole : xs.extract 0 xs.size = xs := by
    apply Array.toList_inj.mp
    rw [asExtract, List.drop_zero, Nat.sub_zero, ← Array.length_toList, List.take_length]
  have init := accumulate xs ops ⟨0, xs.size⟩
  have upper : w.hi ≤ xs.size := init.1
  have arr : ys = xs.extract w.lo w.hi := by
    have first := init.2
    dsimp only at first
    rw [whole] at first
    exact first
  have asList : ys.toList = (xs.toList.drop w.lo).take (w.hi - w.lo) :=
    (congrArg Array.toList arr).trans (asExtract _ _ _)
  refine ⟨upper, arr, ?_, asList, ?_, ?_⟩
  · rw [arr, Array.size_extract, Nat.min_eq_left upper]
  · rw [arr, cutoff]
    constructor
    · rintro (h | h)
      · exact .inl (Nat.le_antisymm upper h)
      · exact .inr h
    · rintro (h | h)
      · exact .inl (Nat.le_of_eq h.symm)
      · exact .inr h
  · intro k
    rw [← Array.getElem?_toList, asList, List.getElem?_take, List.getElem?_drop,
      Array.getElem?_toList]

theorem fuseAll (xs : Array α) (ops : List Op) :
    ops.foldl onArray xs = xs.extract (span xs.size ops).lo (span xs.size ops).hi :=
  (fused α xs ops).2.1

/- Four explicit translations back to the older expressions in boundaries.tsv.
   These keep all endpoints exactly as written in those probes. -/
theorem migrations (xs : Array α) (i j : Nat) :
    ((xs.take i).take j).toList = (xs.extract 0 (min j i)).toList ∧
    ((xs.take i).drop j).toList = (xs.extract j (min (min i xs.size) i)).toList ∧
    ((xs.drop i).take j).toList = (xs.extract i (min (i + j) xs.size)).toList ∧
    ((xs.drop i).drop j).toList =
      (xs.extract (i + j) (min (i + (xs.size - i)) xs.size)).toList := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · have h := (accumulate xs [.take j] ⟨0, i⟩).2
    simp only [List.foldl_cons, List.foldl_nil, onArray, advance, Nat.zero_add] at h
    exact congrArg Array.toList h
  · have h := fuseAll xs [.take i, .drop j]
    simp only [span, List.foldl_cons, List.foldl_nil, onArray, advance, Nat.zero_add] at h
    rw [Nat.min_eq_left (Nat.min_le_left i xs.size)]
    exact congrArg Array.toList h
  · have h := fuseAll xs [.drop i, .take j]
    simp only [span, List.foldl_cons, List.foldl_nil, onArray, advance, Nat.zero_add] at h
    exact congrArg Array.toList h
  · have h := fuseAll xs [.drop i, .drop j]
    simp only [span, List.foldl_cons, List.foldl_nil, onArray, advance, Nat.zero_add] at h
    have le : xs.size ≤ i + (xs.size - i) := by
      rcases Nat.le_total i xs.size with hi | hi
      · rw [Nat.add_sub_of_le hi]
        exact Nat.le_refl _
      · exact Nat.le_trans hi (Nat.le_add_right _ _)
    rw [Nat.min_eq_right le]
    exact congrArg Array.toList h

#print axioms compose
#print axioms fused
#print axioms fuseAll
#print axioms migrations

end Slice12299
