universe u v

theorem levelMax (_a : Sort u) (_b : Sort v) : Sort (max u v) = Sort (max v u) := rfl

theorem recTest :
    Nat.rec (motive := fun _ => Nat) 1 (fun _ a => a + 2) 3 = 7 := rfl

theorem quotTest :
    Quot.lift (fun x : Nat => x + 1)
      (fun _ _ (h : _ = _) => congrArg (fun x : Nat => x + 1) h)
      (Quot.mk (@Eq Nat) 3) = 4 := rfl

theorem pairTest (p : Nat × Bool) : (p.1, p.2) = p := rfl

theorem proofTest (p : Prop) (x y : p) : x = y := rfl

theorem letTest : (let a := 5; (a, a + 3).2) = 8 := rfl

theorem betaTest (f : Nat → Nat) : (fun x => f x) = f := rfl

#print axioms levelMax
#print axioms recTest
#print axioms quotTest
#print axioms pairTest
#print axioms proofTest
#print axioms letTest
#print axioms betaTest
