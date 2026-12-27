-- SPDX-License-Identifier: MIT
-- Two costs of extra ring checks. Expect two failures on the pinned builds.
open Lean.Grind
variable {α : Type} [CommRing α] (a b c d x u v w j k : α) (P Q : α → Prop)

-- Only a predicate instance is needed. Adding u*v = 1 triggers a ring check.
example (_ : P ((a+b+c+d)^16)) (h : ∀ t, P t → Q t) :
    Q ((a+b+c+d)^16) := by grind

example (_ : u*v = 1) (_ : P ((a+b+c+d)^16)) (h : ∀ t, P t → Q t) :
    Q ((a+b+c+d)^16) := by grind +verbose -- expect: recursion depth

example (_ : u*v = 1) (_ : P ((a+b+c+d)^16)) (h : ∀ t, P t → Q t) :
    Q ((a+b+c+d)^16) := by grind -ring

-- A small input monomial can still be expensive to reduce against the basis.
example (_ : x*x = a+b+c+d) (_ : P x) (h : ∀ t, P t → Q (t^32))
    (step : ∀ t, Q t → u*v = w) : u*(v+1) = w+u := by grind

example (_ : x*x = a+b+c+d) (_ : P x) (h : ∀ t, P t → Q (t^32) ∧ j*k = 1)
    (step : ∀ t, Q t → u*v = w) : u*(v+1) = w+u := by grind +verbose -- expect: ringSteps

example (_ : x*x = a+b+c+d) (_ : P x) (h : ∀ t, P t → Q (t^4) ∧ j*k = 1)
    (step : ∀ t, Q t → u*v = w) : u*(v+1) = w+u := by grind
