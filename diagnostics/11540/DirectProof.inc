set_option autoImplicit false

def Claim : Prop :=
  ∀ {n : Nat} {s : Unit} {args : ConArgs n s}, List.length (ConArgs.toList args) = n

-- Use structural recursion, independent of the functional induction generator.
theorem direct {n : Nat} {s : Unit} {args : ConArgs n s} : args.toList.length = n :=
  match args with
  | .nil => rfl
  | .cons _ rest => congrArg Nat.succ (direct (args := rest))

-- This valid result covers only vectors of length zero.
theorem zeroOnly {n : Nat} {s : Unit} {args : ConArgs n s} (h : n = 0) :
    args.toList.length = n := by
  subst n
  cases args
  rfl

-- Replace only @direct with @zeroOnly to check that the interface rejects it.
theorem accepted : Claim := @direct
#print axioms direct
#print axioms zeroOnly
#print axioms accepted
