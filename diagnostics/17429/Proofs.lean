-- SPDX-License-Identifier: MIT
-- Controls for the four failing declarations. No extra ring hypotheses.
open Lean.Grind
namespace RingChecks
variable {α β : Type} [CommRing α] (f g : α → β) (P Q : α → Prop)

theorem cube (x : α) (hx : x^2 = 1) (h : ∀ t, f t = g (t^3)) :
    f x = g x := by
  have e : x^3 = x := by rw [Semiring.pow_succ, hx, Semiring.one_mul]
  exact (h x).trans (congrArg g e)

-- The auxiliary 4*a*b = 0 and 4 = 0 are unnecessary here.
theorem two (x y z : α) (R : Prop) (hR : R → (2:α) = 0) (p : P x)
    (step : ∀ t, P t → R) : f ((x+x)+y*z) = f (y*z) := by
  have h2 := hR (step x p)
  have h11 : (2 : α) = 1 + 1 := Semiring.ofNat_add 1 1
  have e : x+x = 0 := by
    calc
      x+x = (1+1)*x := by rw [Semiring.right_distrib, Semiring.one_mul]
      _ = 0 := by rw [← h11, h2, Semiring.zero_mul]
  rw [e, Semiring.add_comm, Semiring.add_zero]

theorem predicate (a b c d : α) (p : P ((a+b+c+d)^16)) (h : ∀ t, P t → Q t) :
    Q ((a+b+c+d)^16) :=
  h _ p

theorem product (x u v w j k : α) (p : P x) (h : ∀ t, P t → Q (t^32) ∧ j*k = 1)
    (step : ∀ t, Q t → u*v = w) : u*(v+1) = w+u := by
  have e := step _ (h x p).1
  rw [Semiring.left_distrib, Semiring.mul_one, e]

#print axioms cube
#print axioms two
#print axioms predicate
#print axioms product
end RingChecks
