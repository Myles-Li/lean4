-- Based on pbevin's core example in leanprover/lean4#17531.
example (u v : Nat) (S : Prop) (h : S ∧ u + 0 = v) : True := by
  rw? at h
  trivial

example (u v : Nat) (S : Prop) (h : S ∧ u + 0 = v) : True := by
  rw [Nat.add_zero] at h
  trivial
