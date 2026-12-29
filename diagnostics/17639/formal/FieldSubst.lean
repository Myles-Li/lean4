/- SPDX-License-Identifier: MIT -/
import Init

/- A small syntax with simultaneous substitution for an external telescope.
   The argument lists are in index order (last binder first). Arguments
   supplied to a closed declaration are assumed to be closed in this syntax.
   The theorem concerns substitution on constructor fields, after the head
   and universe instantiation have been fixed. -/
namespace FieldSubst

inductive T where
  | atom (label : Nat)
  | var (idx : Nat)
  | app (f x : T)
  | lam (body : T)
open T

def within (depth : Nat) : T → Prop
  | atom _ => True
  | var i => i < depth
  | app f x => within depth f ∧ within depth x
  | lam b => within (depth+1) b

-- External indices are resolved in a simultaneous substitution. An
-- out-of-range slot is left untouched. The direct-slot rule requires a hit.
def put (args : List T) (depth : Nat) : T → T
  | atom a => atom a
  | var i => if i < depth then var i else args[i-depth]?.getD (var i)
  | app f x => app (put args depth f) (put args depth x)
  | lam b => lam (put args (depth+1) b)

def hit (x : T) (a b : List T) : Prop :=
  within 0 x ∨ ∃ i v, x = var i ∧ a[i]? = some v ∧ b[i]? = some v

-- 'skip' includes the constructor parameters and all preceding fields.
def read (args fields : List T) (skip : Nat) : Option T :=
  (fields.map (put args 0))[skip]?

theorem claim (a b pre post : List T) (x : T) (h : hit x a b) :
    read a (pre ++ x :: post) pre.length =
    read b (pre ++ x :: post) pre.length := by
  have stable (args : List T) (e : T) (d : Nat) (ok : within d e) :
      put args d e = e := by
    induction e generalizing d with
    | atom => rfl
    | var i =>
        have h : i < d := ok
        simp [put, h]
    | app f x ih jh =>
        rw [put, ih d ok.1, jh d ok.2]
    | lam b ih =>
        rw [put, ih (d+1) ok]
  have eq : put a 0 x = put b 0 x := by
    rcases h with h | ⟨i,v,rfl,ha,hb⟩
    · exact (stable a x 0 h).trans (stable b x 0 h).symm
    · simp [put,ha,hb]
  induction pre with
  | nil => exact congrArg some eq
  | cons _ _ ih => exact ih

-- Inputs use application order. This supplies a hit for a variable indexed
-- from the right. The index and arity hypotheses are explicit.
theorem byPosition (a b pre post : List T) {i : Nat} (len : a.length = b.length)
    (bound : i < a.length) (v : T)
    (left : a[a.length-1-i]? = some v) (right : b[a.length-1-i]? = some v) :
    read a.reverse (pre ++ var i :: post) pre.length =
    read b.reverse (pre ++ var i :: post) pre.length := by
  apply claim
  have bnd : i < b.length := len ▸ bound
  exact Or.inr ⟨i,v,rfl,(List.getElem?_reverse bound).trans left,
    (List.getElem?_reverse bnd).trans (by rw [← len]; exact right)⟩

-- The first argument agrees. The selected variable is the last argument.
theorem wrongOrder :
    read [atom 1, atom 0] [var 0] 0 ≠ read [atom 2, atom 0] [var 0] 0 := by
  intro e
  change some (atom 1) = some (atom 2) at e
  cases e

-- A lambda can contain a loose argument even when its outermost index is bound.
theorem loose :
    read [atom 1] [lam (var 1)] 0 ≠ read [atom 2] [lam (var 1)] 0 := by
  intro e
  change some (lam (atom 1)) = some (lam (atom 2)) at e
  cases e

#print axioms claim
#print axioms byPosition
#print axioms wrongOrder
#print axioms loose
end FieldSubst
