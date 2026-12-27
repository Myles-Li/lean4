import RecoveryProof

/- Conditional bridge to a bounded model of the stock recursion.
   The native primitive and partial visitor have explicit hypotheses. -/
namespace Recovery
open Lean

inductive Seen : CollectMVars.State → Prop
  | empty : Seen {}
  | visit {s} (e : Expr) : Seen s → Seen (e.collectMVars s)

def FreshVisit : Prop :=
  ∀ (e : Expr) (s : CollectMVars.State) (q : MVarId), Seen s →
    (e.collectMVars {}).result = #[q] → q ∉ s.result.toList →
    (e.collectMVars s).result = s.result.push q

/-- Local stability obligation for a pending target blocked on an open path. -/
def StuckStep (c : MetavarContext) : Prop :=
  ∀ (p q : MVarId) (xs ps : List MVarId), c.getDelayedMVarAssignmentCore? p = none →
    ((c.getExprAssignmentCore? p = none ∧ q = p) ∨
     (∃ rhs, c.getExprAssignmentCore? p = some rhs ∧ SingletonResult rhs q)) →
    TablePath c q xs ps → ∃ e, instantiateMVarsCore c (mkMVar p) = (e, c) ∧
      (e.collectMVars {}).result = #[q]

/-- Replay after the current id has been recorded. Reject a different
    number of newly discovered ids at any link. -/
def replay : Nat → MetavarContext → CollectMVars.State → MVarId →
    Option (List MVarId × MetavarContext)
  | 0, _, _, _ => none
  | n+1, c, s, d =>
    match c.getDelayedMVarAssignmentCore? d with
    | none => some (s.result.toList, c)
    | some da =>
      let (e, c') := instantiateMVarsCore c (mkMVar da.mvarIdPending)
      let t := e.collectMVars s
      match t.result.toList.drop s.result.size with
      | [q] => replay n c' t q
      | _ => none

private theorem TablePath.first {c d xs ps} (h : TablePath c d xs ps) : d ∈ xs := by
  cases h <;> simp

private theorem TablePath.replay_eq {c d xs ps} (h : TablePath c d xs ps)
    (native : StuckStep c) (visit : FreshVisit) (s : CollectMVars.State) (pre : List MVarId)
    (seen : Seen s) (cur : s.result.toList = pre ++ [d]) (fresh : (pre ++ xs).Nodup) :
    replay xs.length c s d = some (pre ++ xs, c) := by
  induction h generalizing s pre with
  | leaf _ hd => simp [replay, hd, cur]
  | @link d da q xs ps _ hd hp step tail ih =>
    have nd : ((pre ++ [d]) ++ xs).Nodup := by simpa using fresh
    have freshQ : q ∉ s.result.toList := by
      rw [cur]
      intro mem
      exact (List.nodup_append.mp nd).2.2 q mem q tail.first rfl
    obtain ⟨e, he, hr⟩ := native _ _ _ _ hp step tail
    have added := visit e s q seen hr freshQ
    have next : (e.collectMVars s).result.toList = (pre ++ [d]) ++ [q] := by
      rw [added, Array.toList_push, cur]
    have newId : (e.collectMVars s).result.toList.drop s.result.size = [q] := by
      rw [added, Array.toList_push]
      exact List.drop_left' (by simp)
    have recEq := ih (e.collectMVars s) (pre ++ [d]) (.visit e seen) next nd
    simp only [List.length_cons, replay, hd, he, newId]
    simpa using recEq

theorem openChain_replay {c fuel d ids} {root : Expr}
    (first : (root.collectMVars {}).result = #[d])
    (hit : openChain? c fuel d #[] = some ids)
    (native : StuckStep c) (visit : FreshVisit) :
    replay ids.toList.length c (root.collectMVars {}) d = some (ids.toList, c) := by
  obtain ⟨_, path, unique, _⟩ := openChain_certificate hit
  exact path.replay_eq native visit _ [] (.visit root .empty)
    (by simp [first]) (by simpa using unique)

#print axioms Recovery.openChain_replay
end Recovery
