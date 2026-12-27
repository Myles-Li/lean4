example (P Q : Prop) (e : P = Q) (q : Q) : P := by
  rw?
  exact q

example (a : Nat) : 1 * a = a := by
  rw?
