set_option autoImplicit false in
def Claim : Prop :=
  ∀ {n : Nat} {s : Unit} {args : ConArgs n s}, List.length (ConArgs.toList args) = n
