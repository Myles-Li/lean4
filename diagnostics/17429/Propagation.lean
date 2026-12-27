-- SPDX-License-Identifier: MIT
-- Paired probes for leanprover/lean4#17429. Expect two grind failures.
open Lean.Grind
variable {α β : Type} [CommRing α] (f g : α → β) (P : α → Prop)

-- The same instance is either present initially or produced by E-matching.
example (x : α) (_ : x^2 = 1) (h : f x = g (x^3)) :
    f x = g x := by grind

example (x : α) (_ : x^2 = 1) (h : ∀ t, f t = g (t^3)) :
    f x = g x := by grind +verbose -- expect: late cube

-- Both arguments are already present. R delays the new constant equation.
-- With coefficient 4 the queued equation reduces to zero on the first pass.
example (x y z a b : α) (R : Prop) (_ : 4*a*b = 0) (_ : (4:α) = 0)
    (_ : R → (2:α) = 0) (_ : P x) (_ : ∀ t, P t → R) :
    f ((x+x)+y*z) = f (y*z) := by grind +verbose -- expect: empty basis

-- With coefficient 2 there is still a basis element to requeue when 2 = 0 arrives.
example (x y z a b : α) (R : Prop) (_ : 2*a*b = 0) (_ : (4:α) = 0)
    (_ : R → (2:α) = 0) (_ : P x) (_ : ∀ t, P t → R) :
    f ((x+x)+y*z) = f (y*z) := by grind
