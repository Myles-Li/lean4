def Goal : Nat → Prop
  | 0 => True
  | n + 1 => Nat → Goal n

theorem intended : Goal 1000 := by
  repeat intro
  assumption
  exact True.intro

#print axioms intended
theorem stillWorks : True := True.intro
#print axioms stillWorks
