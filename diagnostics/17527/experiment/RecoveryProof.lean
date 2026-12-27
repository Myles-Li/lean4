import Recovery

/- Local proof for the recognizer in Recovery.lean. The context is the one
   after the initial instantiation. No C++ primitive is axiomatized here. -/
namespace Recovery
open Lean

/-- The stock empty-state collector returns one distinct id. The predicate
allows multiple occurrences. It does not reimplement the partial collector. -/
def SingletonResult (e : Expr) (d : MVarId) : Prop :=
  e.hasLevelMVar = false ∧ (e.collectMVars {}).result = #[d]

theorem chainHead_shape {e : Expr} {d : MVarId} (h : chainHead? e = some d) :
    SingletonResult e d := by
  delta chainHead? at h
  cases ht : e.hasLevelMVar with
  | true =>
    rw [ht] at h
    cases h
  | false =>
    rw [ht] at h
    refine ⟨ht, ?_⟩
    generalize hm : (e.collectMVars {}).result = a at h ⊢
    rcases a with ⟨_ | ⟨x, _ | ⟨y, ys⟩⟩⟩
    · cases h
    · cases h
      rfl
    · cases h

theorem chainHead_iff {e : Expr} {d : MVarId} :
    chainHead? e = some d ↔ SingletonResult e d := by
  refine ⟨chainHead_shape, ?_⟩
  rintro ⟨ht, hr⟩
  delta chainHead?
  rw [ht, hr]
  rfl

def pending? (c : MetavarContext) (d : MVarId) :=
  (c.getDelayedMVarAssignmentCore? d).map (·.mvarIdPending)

def next? (c : MetavarContext) (p : MVarId) : Option MVarId :=
  match c.getExprAssignmentCore? p with
  | none => some p
  | some rhs => chainHead? rhs

structure Edge (c : MetavarContext) (d p q : MVarId) : Prop where
  free : c.getExprAssignmentCore? d = none
  delayed : pending? c d = some p
  direct : c.getDelayedMVarAssignmentCore? p = none
  next : next? c p = some q

inductive Path (c : MetavarContext) : MVarId → List MVarId → List MVarId → Prop
  | leaf {d} (he : c.getExprAssignmentCore? d = none)
      (hd : c.getDelayedMVarAssignmentCore? d = none) : Path c d [d] []
  | link {d p q xs ps} (edge : Edge c d p q) (tail : Path c q xs ps) :
      Path c d (d :: xs) (p :: ps)

private theorem path_of_hit {c : MetavarContext} {fuel : Nat} {d : MVarId}
    {acc ids : Array MVarId} (h : openChain? c fuel d acc = some ids) :
    ∃ xs ps, Path c d xs ps ∧ ids.toList = acc.toList ++ xs := by
  induction fuel generalizing d acc with
  | zero => simp [openChain?] at h
  | succ fuel ih =>
    cases he : c.getExprAssignmentCore? d with
    | some _ => simp [openChain?, he, guard] at h; cases h
    | none =>
      cases hd : c.getDelayedMVarAssignmentCore? d with
      | none =>
        simp [openChain?, he, hd, guard] at h
        subst ids
        exact ⟨_, _, .leaf he hd, by simp⟩
      | some da =>
        have hp : pending? c d = some da.mvarIdPending := by simp [pending?, hd]
        cases hpd : c.getDelayedMVarAssignmentCore? da.mvarIdPending with
        | some _ => simp [openChain?, he, hd, hpd, guard] at h; cases h
        | none =>
          cases hpe : c.getExprAssignmentCore? da.mvarIdPending with
          | none =>
            simp [openChain?, he, hd, hpd, hpe, guard] at h
            subst ids
            exact ⟨_, _, .link ⟨he, hp, hpd, by simp [next?, hpe]⟩ (.leaf hpe hpd), by simp⟩
          | some rhs =>
            cases hm : earlyMiss rhs
            case true => simp [openChain?, he, hd, hpd, hpe, hm, guard] at h; cases h
            simp [openChain?, he, hd, hpd, hpe, hm, guard] at h
            cases hr : chainHead? rhs with
            | none => simp [hr] at h
            | some q =>
              simp [hr] at h
              obtain ⟨xs, ps, tail, eq⟩ := ih h
              exact ⟨_, _, .link ⟨he, hp, hpd, by simp [next?, hpe, hr]⟩ tail, by simpa using eq⟩


theorem Edge.shape {c : MetavarContext} {d p q : MVarId} (a : Edge c d p q) :
    (c.getExprAssignmentCore? p = none ∧ q = p) ∨
    (∃ rhs, c.getExprAssignmentCore? p = some rhs ∧ SingletonResult rhs q) := by
  have h := a.next
  cases he : c.getExprAssignmentCore? p with
  | none =>
    simp [next?, he] at h
    exact .inl ⟨rfl, h.symm⟩
  | some rhs =>
    simp [next?, he] at h
    exact .inr ⟨rhs, rfl, chainHead_shape h⟩

private theorem Edge.sameNext {c : MetavarContext} {d p q d' p' q' : MVarId}
    (a : Edge c d p q) (b : Edge c d' p' q') (h : d = d' ∨ p = p') : q = q' := by
  have hp : p = p' := by
    rcases h with e | e
    · subst d'
      exact Option.some.inj (a.delayed.symm.trans b.delayed)
    · exact e
  subst p'
  exact Option.some.inj (a.next.symm.trans b.next)

private theorem Edge.notLeaf {c : MetavarContext} {d p q : MVarId}
    (a : Edge c d p q) (hd : c.getDelayedMVarAssignmentCore? d = none) : False := by
  have h := a.delayed
  simp [pending?, hd] at h

private theorem Path.unique {c : MetavarContext} {d : MVarId} {xs ys ps qs : List MVarId}
    (a : Path c d xs ps) (b : Path c d ys qs) : xs = ys := by
  induction a generalizing ys qs with
  | leaf _ hd =>
    cases b with
    | leaf => rfl
    | link e _ => exact (e.notLeaf hd).elim
  | link e _ ih =>
    cases b with
    | leaf _ hd => exact (e.notLeaf hd).elim
    | link f tail =>
      have h := e.sameNext f (.inl rfl)
      cases h
      rw [ih tail]

private theorem Path.shorter {c : MetavarContext} {r d p q : MVarId}
    {xs ys ps qs : List MVarId} (a : Path c r xs ps) (e : Edge c d p q)
    (b : Path c q ys qs) (mem : d ∈ xs ∨ p ∈ ps) : ys.length < xs.length := by
  revert mem
  induction a with
  | leaf _ hd =>
    intro mem
    simp at mem
    subst d
    exact (e.notLeaf hd).elim
  | @link u v w _ _ f tail ih =>
    intro mem
    by_cases h : d = u ∨ p = v
    · have eq := e.sameNext f h
      cases eq
      rw [Path.unique b tail]
      simp
    · apply Nat.lt_succ_of_lt
      apply ih
      simp only [List.mem_cons] at mem
      rcases mem with (h' | h') | (h' | h')
      · exact (h (.inl h')).elim
      · exact .inl h'
      · exact (h (.inr h')).elim
      · exact .inr h'

theorem Path.nodup {c : MetavarContext} {d : MVarId} {xs ps : List MVarId}
    (a : Path c d xs ps) : xs.Nodup ∧ ps.Nodup := by
  induction a with
  | leaf => simp
  | link e tail ih =>
    refine ⟨List.nodup_cons.mpr ⟨?_, ih.1⟩, List.nodup_cons.mpr ⟨?_, ih.2⟩⟩
    · exact fun h => Nat.lt_irrefl _ (tail.shorter e tail (.inl h))
    · exact fun h => Nat.lt_irrefl _ (tail.shorter e tail (.inr h))

/-- A table specification in terms of the stock empty-state collector.
The first list contains all returned ids, ending in the single open leaf.
The second contains the successive pending targets. For the last edge,
an unassigned pending target is itself the next and final returned id. -/
inductive TablePath (c : MetavarContext) : MVarId → List MVarId → List MVarId → Prop
  | leaf {d} (he : c.getExprAssignmentCore? d = none)
      (hd : c.getDelayedMVarAssignmentCore? d = none) : TablePath c d [d] []
  | link {d da q xs ps} (he : c.getExprAssignmentCore? d = none)
      (hd : c.getDelayedMVarAssignmentCore? d = some da)
      (hp : c.getDelayedMVarAssignmentCore? da.mvarIdPending = none)
      (step : (c.getExprAssignmentCore? da.mvarIdPending = none ∧ q = da.mvarIdPending) ∨
        (∃ rhs, c.getExprAssignmentCore? da.mvarIdPending = some rhs ∧ SingletonResult rhs q))
      (tail : TablePath c q xs ps) :
      TablePath c d (d :: xs) (da.mvarIdPending :: ps)

private theorem Path.raw {c : MetavarContext} {d : MVarId} {xs ps : List MVarId}
    (a : Path c d xs ps) : TablePath c d xs ps := by
  induction a with
  | leaf he hd => exact .leaf he hd
  | @link u v w _ _ e _ ih =>
    have hr := e.delayed
    cases hd : c.getDelayedMVarAssignmentCore? u with
    | none => simp [pending?, hd] at hr
    | some da =>
      simp [pending?, hd] at hr
      subst v
      exact .link e.free hd e.direct e.shape ih

/-- Only the fresh, empty accumulator has the unconditional no-duplicate
guarantee. An arbitrary incoming array can already have duplicates. -/
theorem openChain_certificate {c : MetavarContext} {fuel : Nat} {d : MVarId}
    {ids : Array MVarId} (h : openChain? c fuel d #[] = some ids) :
    ∃ ps, TablePath c d ids.toList ps ∧ ids.toList.Nodup ∧ ps.Nodup := by
  obtain ⟨xs, ps, path, eq⟩ := path_of_hit h
  simp at eq
  rw [eq]
  exact ⟨ps, path.raw, path.nodup⟩

#print axioms Recovery.openChain_certificate
#print axioms Recovery.chainHead_shape
#print axioms Recovery.chainHead_iff
end Recovery
