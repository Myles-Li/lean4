import Projection

namespace Audit12732
open Lean Projection12732

/-- A batch reader that skips editor-only calls directly. -/
def batch (t : OptionDecls) : List Call → Except Name OptionDecls
  | [] => .ok t
  | w :: ws =>
    if w.extra then batch t ws
    else if t.contains w.key then .error w.key
    else batch (t.insert w.key w.decl) ws

private theorem skip_extra (ws : List Call) (t : OptionDecls) :
    stock t (ws.filter fun w => !w.extra) = batch t ws := by
  induction ws generalizing t with
  | nil => rfl
  | cons w ws ih =>
    cases e : w.extra
    · cases h : t.contains w.key
      · simp only [List.filter_cons, e, Bool.not_false, ite_true, batch, stock, h,
                   Bool.false_eq_true, ite_false]
        exact ih _
      · simp [batch, stock, e, h]
    · simp [batch, e, ih]

theorem accept (r : Maps) (ws : List Call) :
    editor r ws = batch (r.saved.getD r.all) ws :=
  (project_run ws r).trans (skip_extra ws (view r))

#print axioms Audit12732.accept

/-- Ordered writes to the runtime map, keeping an existing entry on an extra collision. -/
def writes (t : OptionDecls) : List Call → OptionDecls
  | [] => t
  | w :: ws =>
    if w.extra && t.contains w.key then writes t ws
    else writes (t.insert w.key w.decl) ws

/-- Read both maps on success. -/
def observe (r : Maps) : List Call → Except Name (OptionDecls × OptionDecls)
  | [] => .ok (view r, r.all)
  | w :: ws =>
    match update r w with
    | .error key => .error key
    | .ok r' => observe r' ws

theorem check_both (ws : List Call) (r : Maps) :
    observe r ws =
      (stock (view r) (ws.filter fun w => !w.extra)).map (fun v => (v, writes r.all ws)) := by
  induction ws generalizing r with
  | nil => rfl
  | cons w ws ih =>
    cases e : w.extra
    · cases h : (view r).contains w.key
      · simp only [observe, update, e, h, Bool.false_eq_true, ite_false, List.filter_cons,
          Bool.not_false, ite_true, stock, ih, writes, Bool.false_and]
        cases r with
        | mk a s => cases s <;> rfl
      · simp [observe, update, stock, e, h, Except.map]
    · cases h : r.all.contains w.key <;> simp [observe, update, e, h, ih, writes, view]
      rfl

#print axioms Audit12732.check_both

private def start : Maps := ⟨mkNameMap OptionDecl, none⟩
private def extra : Call :=
  ⟨true, `auditHidden, { name := `auditHidden, declName := `provider, defValue := .ofBool false }⟩
private def visible : Call :=
  ⟨false, `auditHidden, { name := `auditHidden, declName := `replacement, defValue := .ofNat 9 }⟩

private def lookup (t : OptionDecls) : String :=
  match t.find? `auditHidden with
  | none => "absent"
  | some d => if d.defValue == .ofNat 9 then "Nat" else if d.defValue == .ofBool false then "Bool" else "other"

private def readKey (ws : List Call) : String :=
  match observe start ws with
  | .error _ => "duplicate"
  | .ok (v, t) => lookup v ++ "/" ++ lookup t

#eval [readKey [extra], readKey [extra, visible], readKey [visible, extra], readKey [visible, visible]]
end Audit12732
