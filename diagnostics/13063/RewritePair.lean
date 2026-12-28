/- Inspired by Sébastien Gouëzel’s rewrite in Mathlib’s Riemannian bundle file.
   https://github.com/leanprover-community/mathlib4/blob/3b6ff0bc4f55f495fb9abe1e09162a3be7bed6d4/Mathlib/Topology/VectorBundle/Riemannian.lean#L167-L178
   OpenAI Codex agents developed this regression test. No human review has taken place.

   At pending limit 1, rw [read_eq] fails while rw [read_eq x] works.
   A failed rewrite alone cannot tell us which instance, if any, Lean selected.
   These checks leave the cache design open. -/

class Key (α : Type) where code : Nat
class Packed (α : Type) extends Key α
structure Box (α : Type) [Key α]

instance : Key Unit := ⟨0⟩
instance : Packed Unit where code := 0
instance {α} [Key α] : Key (Box α) := ⟨0⟩
instance {α} [Packed α] : Packed (Box α) where code := 0

def readKey {α} [k : Key α] (_ : α) := k.code
theorem read_eq {α} [p : Packed α] (x : α) : readKey x = p.code := rfl

set_option maxSynthPendingDepth 1 in
example (x : Box (Box Unit)) : readKey x = 0 := by
  fail_if_success rw [read_eq]
  rw [read_eq x] <;> rfl

-- The fallback offers code 1. The bare rewrite still fails at limit 1 and works at 2.
instance (priority := low) fallbackBox {α} [Key α] : Packed (Box α) where code := 1

set_option maxSynthPendingDepth 1 in
example (x : Box (Box Unit)) : readKey x = 0 := by
  have h := read_eq x
  fail_if_success rw [read_eq]
  rw [h] <;> rfl

set_option maxSynthPendingDepth 2 in
example (x : Box (Box Unit)) : readKey x = 0 := by
  rw [read_eq] <;> rfl
