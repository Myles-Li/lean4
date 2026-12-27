def P : Nat → Prop
  | 0 => True
  | n+1 => Nat → P n

example : P 1000 := by
  repeat intro
  fail "boom"
  exact True.intro
