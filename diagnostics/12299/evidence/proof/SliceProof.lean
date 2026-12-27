-- SPDX-License-Identifier: MIT
-- Independent semantic and syntactic checks for leanprover/lean4#12299.
-- The definitions and acceptance criteria precede the proof section.
import Init

namespace Slice12299

universe u

/- Specification. Programs are in execution order. The empty program is allowed.
   All indices are unrestricted, including reversed and out-of-bounds intervals. -/

inductive Op where
  | take (n : Nat)
  | drop (n : Nat)
  | extract (i j : Nat)

def onArray {α : Type u} (xs : Array α) : Op → Array α
  | .take n => xs.take n
  | .drop n => xs.drop n
  | .extract i j => xs.extract i j

def onList {α : Type u} (xs : List α) : Op → List α
  | .take n => xs.take n
  | .drop n => xs.drop n
  | .extract i j => xs.extract i j

def SemanticClaim : Prop :=
  ∀ (α : Type u) (xs : Array α) (ops : List Op),
    (ops.foldl onArray xs).toList = ops.foldl onList xs.toList ∧
    (ops.foldl onList xs.toList).toArray = ops.foldl onArray xs

def BoundaryClaim : Prop :=
  ∀ (α : Type u) (xs : Array α) (i j : Nat),
    (xs.drop i).toList = xs.toList.drop i ∧
    (xs.take i).toList = xs.toList.take i ∧
    (xs.toList.drop i).take (xs.size - i) = xs.toList.drop i ∧
    ((xs.extract i j).toList = xs.toList.drop i ↔ xs.size ≤ j ∨ xs.size ≤ i)

/- Isolated word calculus. Each atom acts on the incoming list.
   The macro for the old route bundles a drop and a take using the *same* input.
   Extract is represented by one atom on each side of conversion.
   Index arithmetic, other list rules and the Lean simplifier are outside the model. -/

inductive Atom where
  | array (o : Op)
  | list (o : Op)
  | oldDrop (i : Nat)

def eval {α : Type u} (xs : List α) : Atom → List α
  | .array o => (onArray xs.toArray o).toList
  | .list o => onList xs o
  | .oldDrop i => (xs.drop i).take (xs.length - i)

def canon : Atom → Atom
  | .array o | .list o => .list o
  | .oldDrop i => .list (.drop i)

inductive Rule : Atom → Atom → Prop where
  | direct (o) : Rule (.array o) (.list o)
  | expand (i) : Rule (.array (.drop i)) (.oldDrop i)
  | trim (i) : Rule (.oldDrop i) (.list (.drop i))

abbrev Word := List Atom

inductive Step : Word → Word → Prop where
  | head {x y xs} : Rule x y → Step (x :: xs) (y :: xs)
  | tail {x xs ys} : Step xs ys → Step (x :: xs) (x :: ys)

inductive Path : Word → Nat → Word → Prop where
  | refl (xs) : Path xs 0 xs
  | cons {xs ys zs n} : Step xs ys → Path ys n zs → Path xs (n+1) zs

def Normal (xs : Word) : Prop := ∀ ys, ¬Step xs ys

def WordClaim : Prop :=
  (∀ (α : Type u) (xs : Array α) (ops : List Op),
    (ops.map Atom.array).foldl eval xs.toList = (ops.foldl onArray xs).toList ∧
    (ops.map Atom.list).foldl eval xs.toList = ops.foldl onList xs.toList) ∧
  (∀ xs : Word, Normal (xs.map canon) ∧ ∃ n, Path xs n (xs.map canon)) ∧
  (∀ (xs ys : Word) (n : Nat), Path xs n ys →
    n ≤ 2 * xs.length ∧ (Normal ys → ys = xs.map canon) ∧
    ∀ (α : Type u) (input : List α), xs.foldl eval input = ys.foldl eval input) ∧
  (∀ k : Nat, ∃ xs ys : Word, xs.length = k ∧ Path xs (2 * k) ys ∧ Normal ys)

def Claim : Prop := SemanticClaim.{u} ∧ BoundaryClaim.{u} ∧ WordClaim.{u}

/- Proofs -/

variable {α : Type u}

theorem trim (xs : List α) (i : Nat) :
    (xs.drop i).take (xs.length - i) = xs.drop i :=
  List.take_of_length_le (by rw [List.length_drop]; exact Nat.le_refl _)

/- A second route to the library equality Array.toList_extract.
   Prove the accumulator invariant from the loop equations. -/
theorem loop (xs ys : Array α) (n i : Nat) :
    (Array.extract.loop xs n i ys).toList =
      ys.toList ++ (xs.toList.drop i).take n := by
  induction n generalizing ys i with
  | zero => rw [Array.extract_loop_zero, List.take_zero, List.append_nil]
  | succ n ih =>
    by_cases h : i < xs.size
    · have hl : i < xs.toList.length := by rw [Array.length_toList]; exact h
      rw [Array.extract_loop_succ h, ih, Array.toList_push, List.append_assoc,
        List.drop_eq_getElem_cons hl, List.take_succ_cons, Array.getElem_toList]
      rfl
    · have hl : xs.toList.length ≤ i := by rw [Array.length_toList]; exact Nat.le_of_not_gt h
      rw [Array.extract_loop_of_ge (Nat.le_of_not_gt h), List.drop_eq_nil_of_le hl,
        List.take_nil, List.append_nil]

theorem asExtract (xs : Array α) (i j : Nat) :
    (xs.extract i j).toList = (xs.toList.drop i).take (j - i) := by
  simp only [Array.extract, Array.emptyWithCapacity_eq, loop, Nat.sub_eq]
  rw [← Nat.sub_min_sub_right, ← List.take_take, ← Array.length_toList, trim]
  rfl

theorem asDrop (xs : Array α) (i : Nat) :
    (xs.drop i).toList = xs.toList.drop i := by
  rw [Array.drop_eq_extract, asExtract, ← Array.length_toList]
  exact trim _ _

theorem asTake (xs : Array α) (i : Nat) :
    (xs.take i).toList = xs.toList.take i := by
  rw [Array.take_eq_extract, asExtract, Nat.sub_zero, List.drop_zero]

theorem cutoff (xs : Array α) (i j : Nat) :
    (xs.extract i j).toList = xs.toList.drop i ↔ xs.size ≤ j ∨ xs.size ≤ i := by
  rw [asExtract]
  constructor
  · intro h
    have hl := congrArg List.length h
    rw [List.length_take, List.length_drop, Array.length_toList] at hl
    have limit : xs.size - i ≤ j - i := hl ▸ Nat.min_le_left _ _
    rcases Nat.le_total i j with hij | hji
    · exact .inl (Nat.le_of_sub_le_sub_right hij limit)
    · rw [Nat.sub_eq_zero_of_le hji] at limit
      exact .inr (Nat.le_of_sub_eq_zero (Nat.eq_zero_of_le_zero limit))
  · intro h
    apply List.take_of_length_le
    rw [List.length_drop, Array.length_toList]
    rcases h with hj | hi
    · exact Nat.sub_le_sub_right hj i
    · rw [Nat.sub_eq_zero_of_le hi]
      exact Nat.zero_le _

theorem boundary : BoundaryClaim.{u} := by
  intro α xs i j
  refine ⟨asDrop xs i, asTake xs i, ?_, cutoff xs i j⟩
  rw [← Array.length_toList]
  exact trim _ _

theorem commute (xs : Array α) (o : Op) :
    (onArray xs o).toList = onList xs.toList o := by
  cases o with
  | drop i => exact asDrop xs i
  | take i => exact asTake xs i
  | extract i j => exact asExtract xs i j

theorem commuteAll (xs : Array α) (ops : List Op) :
    (ops.foldl onArray xs).toList = ops.foldl onList xs.toList := by
  induction ops generalizing xs with
  | nil => rfl
  | cons o ops ih => rw [List.foldl_cons, List.foldl_cons, ih, commute]

theorem semantics : SemanticClaim.{u} := by
  intro α xs ops
  refine ⟨commuteAll xs ops, ?_⟩
  rw [← commuteAll, Array.toArray_toList]

/- Relate both endpoints of the calculus to the actual Array and List programs. -/

theorem arrayEndpoint (xs : Array α) (ops : List Op) :
    (ops.map Atom.array).foldl eval xs.toList = (ops.foldl onArray xs).toList := by
  induction ops generalizing xs with
  | nil => rfl
  | cons o ops ih =>
    rw [List.map_cons, List.foldl_cons, List.foldl_cons, eval, Array.toArray_toList]
    exact ih _

theorem listEndpoint (xs : List α) (ops : List Op) :
    (ops.map Atom.list).foldl eval xs = ops.foldl onList xs := by
  induction ops generalizing xs with
  | nil => rfl
  | cons o ops ih => exact ih (onList xs o)

theorem Rule.sound {x y} (r : Rule x y) (xs : List α) : eval xs x = eval xs y := by
  cases r with
  | direct o => rw [eval, eval, commute, List.toList_toArray]
  | expand i => rw [eval, eval, commute, List.toList_toArray, onList, Slice12299.trim]
  | trim i => exact Slice12299.trim xs i

theorem Step.sound {xs ys} (s : Step xs ys) (input : List α) :
    xs.foldl eval input = ys.foldl eval input := by
  induction s generalizing input with
  | head r => rw [List.foldl_cons, List.foldl_cons, r.sound]
  | tail _ ih => exact ih _

theorem Path.sound {xs ys n} (p : Path xs n ys) (input : List α) :
    xs.foldl eval input = ys.foldl eval input := by
  induction p with
  | refl => rfl
  | cons s _ ih => exact (s.sound input).trans ih

/- A decreasing natural number for every allowed choice of redex. -/

def arrayWeight : Op → Nat
  | .take _ => 1
  | .drop _ => 2
  | .extract _ _ => 1

def weight : Atom → Nat
  | .list _ => 0
  | .array o => arrayWeight o
  | .oldDrop _ => 1

def potential : Word → Nat
  | [] => 0
  | x :: xs => weight x + potential xs

theorem potential_le (xs : Word) : potential xs ≤ 2 * xs.length := by
  induction xs with
  | nil => exact Nat.le_refl 0
  | cons x xs ih =>
    have h : weight x ≤ 2 := by
      cases x with
      | array o =>
        cases o with
        | drop _ => exact Nat.le_refl 2
        | _ => exact Nat.le_succ 1
      | list _ => exact Nat.zero_le 2
      | oldDrop _ => exact Nat.le_succ 1
    rw [potential, List.length_cons, Nat.mul_succ, Nat.add_comm (weight x)]
    exact Nat.add_le_add ih h

theorem Rule.decreases {x y} (r : Rule x y) : weight y < weight x := by
  cases r with
  | direct o =>
    cases o with
    | drop _ => exact Nat.zero_lt_succ 1
    | _ => exact Nat.zero_lt_succ 0
  | expand _ => exact Nat.lt_succ_self 1
  | trim _ => exact Nat.zero_lt_succ 0

theorem Step.decreases {xs ys} (s : Step xs ys) : potential ys < potential xs := by
  induction s with
  | head r => exact Nat.add_lt_add_right r.decreases _
  | tail _ ih => exact Nat.add_lt_add_left ih _

theorem Path.bound {xs ys n} (p : Path xs n ys) : n + potential ys ≤ potential xs := by
  induction p with
  | refl => rw [Nat.zero_add]; exact Nat.le_refl _
  | @cons xs ys zs n s _ ih =>
    rw [Nat.add_right_comm n 1]
    exact Nat.le_trans (Nat.succ_le_succ ih) s.decreases

/- Existence and uniqueness of the normal form. -/

theorem Path.lift {xs ys n} (p : Path xs n ys) (x : Atom) : Path (x :: xs) n (x :: ys) := by
  induction p with
  | refl => exact .refl _
  | cons s _ ih => exact .cons (.tail s) ih

theorem reaches (xs : Word) : ∃ n, Path xs n (xs.map canon) := by
  induction xs with
  | nil => exact ⟨0, .refl _⟩
  | cons x xs ih =>
    obtain ⟨n, p⟩ := ih
    cases x with
    | array o => exact ⟨n+1, .cons (.head (.direct o)) (p.lift _)⟩
    | oldDrop i => exact ⟨n+1, .cons (.head (.trim i)) (p.lift _)⟩
    | list o => exact ⟨n, p.lift _⟩

theorem normal (xs : Word) : Normal (xs.map canon) := by
  induction xs with
  | nil => intro ys h; cases h
  | cons x xs ih =>
    intro ys h
    change Step (canon x :: xs.map canon) ys at h
    cases h with
    | head r => cases x <;> cases r
    | tail h' => exact ih _ h'

theorem Step.canonical {xs ys} (s : Step xs ys) : xs.map canon = ys.map canon := by
  induction s with
  | head r => cases r <;> rfl
  | tail _ ih => rw [List.map_cons, List.map_cons, ih]

theorem Path.unique {xs ys n} (p : Path xs n ys) (h : Normal ys) : ys = xs.map canon := by
  induction p with
  | refl xs =>
    obtain ⟨_, q⟩ := reaches xs
    generalize he : xs.map canon = zs at q ⊢
    cases q with
    | refl => rfl
    | cons s => exact False.elim (h _ s)
  | cons s _ ih => rw [s.canonical]; exact ih h

theorem tight (k : Nat) : ∃ xs ys : Word, xs.length = k ∧ Path xs (2 * k) ys ∧ Normal ys := by
  induction k with
  | zero => exact ⟨[], [], rfl, .refl [], normal []⟩
  | succ k ih =>
    obtain ⟨xs, ys, h, p, hn⟩ := ih
    refine ⟨.array (.drop 1) :: xs, .list (.drop 1) :: ys, ?_, ?_, ?_⟩
    · rw [List.length_cons, h]
    · rw [Nat.mul_succ]
      exact .cons (.head (.expand 1)) (.cons (.head (.trim 1)) (p.lift _))
    · intro zs s
      cases s with
      | head r => cases r
      | tail s' => exact hn _ s'

theorem words : WordClaim.{u} := by
  refine ⟨fun _ xs ops => ⟨arrayEndpoint xs ops, listEndpoint xs.toList ops⟩,
    fun xs => ⟨normal xs, reaches xs⟩, ?_, tight⟩
  intro xs ys n p
  refine ⟨?_, p.unique, fun _ input => p.sound input⟩
  exact Nat.le_trans (Nat.le_add_right _ _) (Nat.le_trans p.bound (potential_le xs))

/- Acceptance. The deliberate weaker answer adds an endpoint restriction. -/

def WeakBoundaryClaim : Prop :=
    ∀ (α : Type u) (xs : Array α) (i j : Nat), j = xs.size →
      (xs.drop i).toList = xs.toList.drop i ∧
      (xs.take i).toList = xs.toList.take i ∧
      (xs.toList.drop i).take (xs.size - i) = xs.toList.drop i ∧
      ((xs.extract i j).toList = xs.toList.drop i ↔ xs.size ≤ j ∨ xs.size ≤ i)

theorem weakBoundary : WeakBoundaryClaim.{u} :=
  fun α xs i j _ => boundary α xs i j

theorem accepted : Claim.{u} := ⟨semantics, boundary, words⟩

#print axioms loop
#print axioms semantics
#print axioms boundary
#print axioms words
#print axioms weakBoundary
#print axioms accepted

end Slice12299
