/- SPDX-License-Identifier: MIT
   Value-level specification for projections. No model of the C++ checker. -/

prelude
import Init.Core

namespace Selection

universe u v w z

variable {I : Sort u}

structure Row (A : I → Sort v) (B : (i : I) → A i → Sort w)
    (C : (i : I) → (x : A i) → B i x → Sort z) where
  log : List Bool
  i : I
  x : A i
  selected : B i x
  tail : C i x selected

variable {A : I → Sort v} {B : (i : I) → A i → Sort w}
    {C : (i : I) → (x : A i) → B i x → Sort z}

def key (r : Row A B C) : PSigma A := ⟨r.i, r.x⟩

def fiber (B : (i : I) → A i → Sort w) (k : PSigma A) : Sort w :=
  B k.fst k.snd

def view (r : Row A B C) : PSigma (fiber B) := ⟨key r, r.selected⟩

/-- Finite compositions of source-level wrappers. -/
inductive Form where
  | bare
  | localDef (f : Form)
  | beta (f : Form)
  | nested (f : Form)

def wrap {R : Sort _} : Form → R → R
  | .bare, r => r
  | .localDef f, r => let p := wrap f r; p
  | .beta f, r => (fun s => s) (wrap f r)
  | .nested f, r => (PProd.mk false (PProd.mk (wrap f r) true)).snd.fst

/-- The selected field reduces to the stored value, independently of both
    the preceding log and the dependent tail. Wrapped forms preserve it.
    The full rows can still differ. When comparing views at different
    keys we retain the key equality and explicitly transport the value. -/
def Claim (A : I → Sort v) (B : (i : I) → A i → Sort w)
    (C : (i : I) → (x : A i) → B i x → Sort z) : Prop :=
  (∀ (i : I) (x : A i) (y : B i x) (t t' : C i x y)
      (l l' : List Bool) (p q : Form),
    let a : Row A B C := ⟨l, i, x, y, t⟩
    let b : Row A B C := ⟨l', i, x, y, t'⟩
    a.selected = y ∧ ((fun s => s) (PProd.mk b true)).fst.selected = y ∧
    view (wrap p a) = view (wrap q b) ∧
    (l ≠ l' → a ≠ b)) ∧
  (∀ a b : Row A B C, view a = view b ↔
    Exists fun e : key a = key b =>
      Eq.ndrec (a := key a) (motive := fiber B) a.selected e = b.selected)

-- Proofs

theorem wrap_id {R : Sort _} (p : Form) (r : R) : wrap p r = r := by
  induction p with
  | bare => rfl
  | localDef _ ih => exact ih
  | beta _ ih => exact ih
  | nested _ ih => exact ih

/-- The key can itself encode any finite dependent prefix. -/
theorem pair_eq {K : Sort u} {F : K → Sort v} (a b : PSigma F) :
    a = b ↔ Exists fun e : a.fst = b.fst =>
      Eq.ndrec (a := a.fst) (motive := F) a.snd e = b.snd := by
  constructor
  case mp =>
    intro h
    cases h
    exact ⟨rfl, rfl⟩
  case mpr =>
    cases a with
    | mk i x =>
      cases b with
      | mk j y =>
        intro h
        cases h with
        | intro e he =>
          change i = j at e
          cases e
          change x = y at he
          cases he
          rfl

theorem strong : Claim A B C := by
  constructor
  case left =>
    intro i x y t t' l l' p q
    refine ⟨rfl, rfl, ?_, ?_⟩
    exact (congrArg view (wrap_id p (⟨l, i, x, y, t⟩ : Row A B C))).trans
        (congrArg view (wrap_id q (⟨l', i, x, y, t'⟩ : Row A B C))).symm
    exact fun h he => h (congrArg Row.log he)
  case right => exact fun a b => pair_eq (view a) (view b)

/-- All fields and conclusions retained, with one extra premise. -/
theorem sameLog :
  (∀ (i : I) (x : A i) (y : B i x) (t t' : C i x y)
      (l l' : List Bool) (p q : Form), l = l' →
    let a : Row A B C := ⟨l, i, x, y, t⟩
    let b : Row A B C := ⟨l', i, x, y, t'⟩
    a.selected = y ∧ ((fun s => s) (PProd.mk b true)).fst.selected = y ∧
    view (wrap p a) = view (wrap q b) ∧
    (l ≠ l' → a ≠ b)) ∧
  (∀ a b : Row A B C, view a = view b ↔
    Exists fun e : key a = key b =>
      Eq.ndrec (a := key a) (motive := fiber B) a.selected e = b.selected) := by
  have full : Claim A B C := strong
  exact ⟨fun i x y t t' l l' p q _ => full.left i x y t t' l l' p q, full.right⟩

/-- Bare first projections on pairs with unrelated second types. -/
theorem fstLet {α : Type u} {β : Type v} {γ : Type w}
    (x : α) (a : β) (b : γ) :
    (x, a).1 = (x, b).1 :=
  let pair := (x, b)
  show (x, a).1 = pair.1 from rfl

/-- Direct conversion compares two projected expressions in the same fiber. -/
theorem throughRedex (i : I) (x : A i) (y : B i x) (t t' : C i x y)
    (l l' : List Bool) :
    (⟨l, i, x, y, t⟩ : Row A B C).selected =
      ((fun s => s) (PProd.mk (⟨l', i, x, y, t'⟩ : Row A B C) true)).fst.selected :=
  rfl

/-- The hypotheses admit a nonempty dependent instance with a proof field. -/
def exampleRow (l : List Bool) : Row Fin
    (fun _ x => Fin (Nat.succ x.val)) (fun _ _ y => y.val = 0) :=
  ⟨l, 1, ⟨0, Nat.zero_lt_succ 0⟩, ⟨0, Nat.zero_lt_succ 0⟩, rfl⟩

theorem witness :
    view (exampleRow List.nil) = view (exampleRow (List.cons true List.nil)) ∧
    exampleRow List.nil ≠ exampleRow (List.cons true List.nil) := by
  refine ⟨rfl, ?_⟩
  intro e
  have h : (List.nil : List Bool) = (List.cons true List.nil) := congrArg Row.log e
  cases h

def flat (i x y : Nat) : Row (fun _ : Nat => Nat)
    (fun _ _ => Nat) (fun _ _ _ => Unit) := ⟨List.nil, i, x, y, ()⟩

theorem sameOther : (flat 1 2 0).x = (flat 1 2 1).x := rfl

theorem differentSelection : (flat 1 2 0).selected ≠ (flat 1 2 1).selected := by
  intro h
  change (0 : Nat) = 1 at h
  cases h

/-- Constant type families permit the same selected value at different keys. -/
theorem differentKeys :
    (flat 0 2 3).selected = (flat 1 2 3).selected ∧
    view (flat 0 2 3) ≠ view (flat 1 2 3) := by
  refine ⟨rfl, ?_⟩
  intro h
  have e : (0 : Nat) = 1 := congrArg (fun s => s.fst.fst) h
  cases e

theorem accepted : Claim A B C := strong

#print axioms accepted
#print axioms sameLog
#print axioms fstLet
#print axioms throughRedex
#print axioms witness
#print axioms sameOther
#print axioms differentSelection
#print axioms differentKeys

end Selection
