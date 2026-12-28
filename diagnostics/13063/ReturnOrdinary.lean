/- Adapted from Sébastien Gouëzel’s Lean #13063 example.
   https://github.com/leanprover/lean4/issues/13063
   OpenAI Codex agents developed this regression test. No human review has taken place.

   The first four Witness queries succeed. Their marks are 1, 2, 0 and 1 at
   pending limits 0, 1, 2 and 3. The second query uses the default limit.
   The premise Allowed b.history checks the selected bundle’s history.
   No instance reads the depth option. -/
class Surface (α : Type) where seed : Nat
class Witness (α : Type) [Surface α] where mark : Nat
class Bundle (α : Type) extends Surface α where history : Nat
class Allowed (n : Nat)

instance via {α} [b : Bundle α] [Allowed b.history] : Witness α where mark := b.history.succ
instance pack {α} [s : Surface α] [w : Witness α] : Bundle α where
  toSurface := s
  history := w.mark
instance (priority := low) leaf {α} [Surface α] : Witness α where mark := 0

set_option maxSynthPendingDepth 0 in
example {α} [Surface α] [Allowed 0] [Allowed 1] :
    (inferInstance : Witness α).mark = 1 := rfl

example {α} [Surface α] [Allowed 0] [Allowed 1] :
    (inferInstance : Witness α).mark = 2 := rfl

set_option maxSynthPendingDepth 2 in
example {α} [Surface α] [Allowed 0] [Allowed 1] :
    (inferInstance : Witness α).mark = 0 := rfl

set_option maxSynthPendingDepth 3 in
example {α} [Surface α] [Allowed 0] [Allowed 1] :
    (inferInstance : Witness α).mark = 1 := rfl

instance global0 : Allowed 0 where

set_option maxSynthPendingDepth 0 in
example {α} [Surface α] : (inferInstance : Witness α).mark = 0 := rfl

set_option maxSynthPendingDepth 0 in
example {α} [Surface α] [Allowed 0] : (inferInstance : Witness α).mark = 1 := rfl
