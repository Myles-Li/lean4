-- SPDX-License-Identifier: MIT
import Init

/- An isolated first-order rewrite system for the slice fragment of leanprover/lean4#12299.
   This models term rewrites, including duplication of indices and array subterms.
   It does not model elaboration, simp scheduling, arbitrary definitional equality,
   conditional rewrites such as Array.extract_of_size_lt, or discharger recursion. -/
namespace SlicePhase

inductive U where
  | toList | toArray | size | length

inductive B where
  | takeA | dropA | takeL | dropL | sub | add | mn | app

inductive T where
  | extractA | extractL

inductive Expr where
  | atom (id : Nat)
  | u (f : U) (x : Expr)
  | b (f : B) (x y : Expr)
  | t (f : T) (x y z : Expr)

open Expr

-- Containers come first, including for the List operations. Atom 0 denotes zero.
-- The two 'move' families include the displayed abbreviations and their expansions.
-- Moving any take is an overapproximation of moving one on an inner extract.
inductive Rule : Expr → Expr → Prop where
  | moveD (x i) :
      Rule (u .toList (b .dropA x i)) (b .dropL (u .toList x) i)
  | moveDExpanded (x i) :
      Rule (u .toList (t .extractA x i (u .size x))) (b .dropL (u .toList x) i)
  | moveT (x i) :
      Rule (u .toList (b .takeA x i)) (b .takeL (u .toList x) i)
  | moveTExpanded (x i) :
      Rule (u .toList (t .extractA x (.atom 0) i)) (b .takeL (u .toList x) i)
  | trim (x i) :
      Rule (b .takeL (b .dropL (u .toList x) i) (b .sub (u .size x) i))
        (b .dropL (u .toList x) i)
  | unfoldD (x i) :
      Rule (b .dropA x i) (t .extractA x i (u .size x))
  | unfoldT (x i) :
      Rule (b .takeA x i) (t .extractA x (.atom 0) i)
  | compose (x i j k l) :
      Rule (t .extractA (t .extractA x i j) k l)
        (t .extractA x (b .add i k) (b .mn (b .add i l) j))
  | project (x i j) :
      Rule (u .toList (t .extractA x i j)) (t .extractL (u .toList x) i j)
  | liftExtract (x i j) :
      Rule (t .extractA (u .toArray x) i j) (u .toArray (t .extractL x i j))
  | listSlice (x i j) :
      Rule (t .extractL x i j) (b .takeL (b .dropL x i) (b .sub j i))
  | combineD (x i j) :
      Rule (b .dropL (b .dropL x i) j) (b .dropL x (b .add i j))
  | sizeExtract (x i j) :
      Rule (u .size (t .extractA x i j)) (b .sub (b .mn j (u .size x)) i)
  | lengthD (x i) :
      Rule (u .length (b .dropL x i)) (b .sub (u .length x) i)
  | lengthT (x i) :
      Rule (u .length (b .takeL x i)) (b .mn i (u .length x))
  | lengthToList (x) :
      Rule (u .length (u .toList x)) (u .size x)
  | sizeToArray (x) :
      Rule (u .size (u .toArray x)) (u .length x)
  | cancelA (x) :
      Rule (u .toArray (u .toList x)) x
  | cancelL (x) :
      Rule (u .toList (u .toArray x)) x
  | minBound (i n) :
      Rule (b .mn (b .add i (b .sub n i)) n) n
  | zeroAdd (x) :
      Rule (b .add (.atom 0) x) x
  | subZero (x) :
      Rule (b .sub x (.atom 0)) x
  | dropZero (x) :
      Rule (b .dropL x (.atom 0)) x

-- Context closure includes all three positions in an extract and both sides of app.
inductive Step : Expr → Expr → Prop where
  | root {x y} : Rule x y → Step x y
  | un {x y} (f) : Step x y → Step (u f x) (u f y)
  | bl {x y} (f z) : Step x y → Step (b f x z) (b f y z)
  | br {x y} (f z) : Step x y → Step (b f z x) (b f z y)
  | tl {x y} (f z w) : Step x y → Step (t f x z w) (t f y z w)
  | tm {x y} (f z w) : Step x y → Step (t f z x w) (t f z y w)
  | tr {x y} (f z w) : Step x y → Step (t f z w x) (t f z w y)

def Claim : Prop := WellFounded (fun y x => Step x y)

-- A single term can have two syntactically distinct terminal descendants.
def Fork : Prop := ∃ x y z, Relation.TransGen Step x y ∧ Relation.TransGen Step x z ∧
  (∀ w, ¬ Step y w) ∧ (∀ w, ¬ Step z w) ∧ y ≠ z

-- Negative control. Add both a conversion of a list drop back to an array
-- extract and cancellation of a take to the precise length of that suffix.
-- Only those instances of the generic conditional rule are needed.
inductive Extra : Expr → Expr → Prop where
  | old {x y} : Step x y → Extra x y
  | back (x i) :
      Extra (u .toArray (b .dropL x i)) (t .extractA (u .toArray x) i (u .size (u .toArray x)))
  | cut (x i) :
      Extra (u .toArray (b .takeL (b .dropL x i) (b .sub (u .length x) i)))
        (u .toArray (b .dropL x i))

def Rejection : Prop := ¬ WellFounded (fun y x => Extra x y)

-- Proofs. This polynomial interpretation is a ranking function, not an estimate
-- of Lean heartbeat usage or term size.
def weight : Expr → Nat
  | .atom _ => 1
  | .u _ x => weight x + 1
  | .b .takeA x i => 2 * weight x + 2 * weight i + 11
  | .b .dropA x i => 4 * weight x + 2 * weight i + 11
  | .b .takeL x i | .b .dropL x i => weight x + weight i + 2
  | .b _ x i => weight x + weight i + 1
  | .t .extractA x i j => 2 * weight x + 2 * weight i + 2 * weight j + 8
  | .t .extractL x i j => weight x + 2 * weight i + weight j + 6

theorem root_decreases {x y} (h : Rule x y) : weight y < weight x := by
  cases h <;> simp only [weight] <;> omega

theorem decreases {x y} (h : Step x y) : weight y < weight x := by
  induction h with
  | root s => exact root_decreases s
  | un => simp only [weight]; omega
  | bl f | br f => cases f <;> simp only [weight] <;> omega
  | tl f | tm f | tr f => cases f <;> simp only [weight] <;> omega

theorem accepted : Claim :=
  WellFounded.subrelation (fun h => decreases h)
    (WellFoundedRelation.measure weight).wellFounded

theorem cycle (x i : Expr) :
    Relation.TransGen (fun y x => Extra x y)
      (u .toArray (b .dropL x i)) (u .toArray (b .dropL x i)) := by
  refine Relation.TransGen.tail ?_ (Extra.back x i)
  refine Relation.TransGen.tail ?_ (Extra.old
    (.tr .extractA (u .toArray x) i (.root (.sizeToArray x))))
  refine Relation.TransGen.tail ?_ (Extra.old (.root (.liftExtract x i (u .length x))))
  refine Relation.TransGen.tail ?_ (Extra.old (.un .toArray (.root (.listSlice x i (u .length x)))))
  exact Relation.TransGen.single (.cut x i)

theorem rejected : Rejection := by
  intro h
  have noCycle := h.transGen.induction
    (C := fun x => ¬ Relation.TransGen (fun y x => Extra x y) x x)
    (u .toArray (b .dropL (.atom 1) (.atom 2))) (fun x ih loop => ih x loop loop)
  exact noCycle (cycle _ _)

-- Two expanded takes. Move the outer nested take first, or fuse first.
-- Both paths project a lone take via ordinary list extraction.
-- The fragment omits List.take_take.
theorem twoTerminalForms : Fork := by
  refine ⟨u .toList (t .extractA (t .extractA (.atom 1) (.atom 0) (.atom 2)) (.atom 0) (.atom 3)),
    b .takeL (b .takeL (u .toList (.atom 1)) (.atom 2)) (.atom 3),
    b .takeL (u .toList (.atom 1)) (b .mn (.atom 3) (.atom 2)), ?_, ?_, ?_, ?_, by intro h; cases h⟩
  · refine Relation.TransGen.tail ?_ (.bl .takeL _ (.br .takeL _ (.root (.subZero _))))
    refine Relation.TransGen.tail ?_ (.bl .takeL _ (.bl .takeL _ (.root (.dropZero _))))
    refine Relation.TransGen.tail ?_ (.bl .takeL _ (.root (.listSlice _ _ _)))
    refine Relation.TransGen.tail ?_ (.bl .takeL _ (.root (.project _ _ _)))
    exact .single (.root (.moveTExpanded _ _))
  · refine Relation.TransGen.tail ?_ (.br .takeL _ (.root (.subZero _)))
    refine Relation.TransGen.tail ?_ (.bl .takeL _ (.root (.dropZero _)))
    refine Relation.TransGen.tail ?_ (.root (.listSlice _ _ _))
    refine Relation.TransGen.tail ?_ (.root (.project _ _ _))
    refine Relation.TransGen.tail ?_
      (.un .toList (.tr .extractA _ _ (.bl .mn _ (.root (.zeroAdd _)))))
    refine Relation.TransGen.tail ?_ (.un .toList (.tm .extractA _ _ (.root (.zeroAdd _))))
    exact .single (.un .toList (.root (.compose _ _ _ _ _)))
  all_goals
    intro w h
    repeat first | cases ‹Step _ _› | cases ‹Rule _ _›

#print axioms accepted
#print axioms rejected
#print axioms twoTerminalForms
end SlicePhase
