-- A local rw macro changes the meaning of the proposed text.
local macro_rules
  | `(tactic| rw $_rules:rwRuleSeq at $_h:term) => `(tactic| skip)

example (P Q : Prop) (e : P = Q) (h : P) : Q ∧ Q := by
  rw [e] at h
  guard_hyp h : P
  fail_if_success guard_hyp h : Q
  rw? at h
  guard_hyp h : Q
  exact ⟨h, h⟩
