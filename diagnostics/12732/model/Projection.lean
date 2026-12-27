/- Pure model for leanprover/lean4#12732. Each call has a known scope. -/
import Lean.Data.Options

namespace Projection12732
open Lean

structure Call where
  extra : Bool
  key : Name
  decl : OptionDecl

structure Maps where
  all : OptionDecls
  saved : Option OptionDecls

def view (r : Maps) : OptionDecls := r.saved.getD r.all

def update (r : Maps) (w : Call) : Except Name Maps :=
  if w.extra then
    if r.all.contains w.key then .ok r
    else .ok ⟨r.all.insert w.key w.decl, some (view r)⟩
  else if (view r).contains w.key then .error w.key
  else .ok ⟨r.all.insert w.key w.decl, r.saved.map (·.insert w.key w.decl)⟩

def stock (t : OptionDecls) : List Call → Except Name OptionDecls
  | [] => .ok t
  | w :: ws =>
    if t.contains w.key then .error w.key
    else stock (t.insert w.key w.decl) ws

def editor (r : Maps) : List Call → Except Name OptionDecls
  | [] => .ok (view r)
  | w :: ws =>
    match update r w with
    | .error key => .error key
    | .ok r' => editor r' ws

/--
For every finite sequence, even with conflicting types, the editor returns the stock
table or fails at the same first duplicate key, given the indicated subsequence.
-/
theorem project_run (ws : List Call) (r : Maps) :
    editor r ws = stock (view r) (ws.filter fun w => !w.extra) := by
  induction ws generalizing r with
  | nil => rfl
  | cons w ws ih =>
    cases e : w.extra
    · cases h : (view r).contains w.key
      · simp only [editor, update, e, h, Bool.false_eq_true, ite_false, List.filter_cons,
          Bool.not_false, ite_true, stock, ih]
        cases r with
        | mk a s => cases s <;> rfl
      · simp [editor, update, stock, e, h]
    · cases h : r.all.contains w.key <;> simp [editor, update, e, h, ih, view]
      rfl

#print axioms Projection12732.project_run
end Projection12732
