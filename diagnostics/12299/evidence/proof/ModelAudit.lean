-- SPDX-License-Identifier: MIT
-- External cross-check of the two models. No simplifier scheduling is assumed.
import SliceTermination
import Growth

namespace ModelAudit

open SliceGrowth SlicePhase

def encode : Index → Expr
  | .len => .u .size (.atom 1)
  | .arg j => .atom (j+2)
  | .add x y => .b .add (encode x) (encode y)
  | .sub x y => .b .sub (encode x) (encode y)
  | .lower x y => .b .mn (encode x) (encode y)

def shortAt (s : Index) : Expr := .b .dropL (.u .toList (.atom 1)) (encode s)
def longAt (b s : Index) : Expr := .b .takeL (shortAt s) (encode (.sub b s))

def AtDepth (k : Nat) : Prop :=
  Relation.TransGen Step (longAt (stop k) (start k)) (shortAt (start k)) ∧
    ∀ {α : Type} (xs : Array α) (idx : Nat → Nat),
      let v := Index.eval idx xs.size
      chain xs idx k = xs.extract (v (start k)) (v (stop k))

def Claim : Prop := ∀ k, AtDepth k

theorem collapse (s : Index) (k : Nat) :
    Relation.TransGen Step (longAt (stop k) s) (shortAt s) := by
  induction k with
  | zero => exact .single (.root (.trim (.atom 1) (encode s)))
  | succ k ih =>
    have step : Step (longAt (stop (k+1)) s) (longAt (stop k) s) :=
      .br .takeL (shortAt s) (.bl .sub (encode s)
        (.root (.minBound (encode (start k)) (encode (stop k)))))
    exact Relation.TransGen.trans (.single step) ih

theorem allDepths (k : Nat) : AtDepth k := by
  refine ⟨collapse _ _, ?_⟩
  intro α xs idx v
  apply Array.toList_inj.mp
  rw [(meaning xs idx k).1, Array.toList_extract]
  exact (meaning xs idx k).2.symm

theorem oneDepth : AtDepth 0 := allDepths 0

theorem accepted : Claim := allDepths

#print axioms collapse
#print axioms accepted

end ModelAudit
