structure Record where
  log : List Bool
  code : Nat

def record (xs : List Bool) : Record := ⟨xs, 7⟩

theorem simple : (record (List.replicate 257 true)).code =
    (record (List.replicate 256 true)).code := rfl

theorem byCode : (record (List.replicate 257 true)).code =
    (record (List.replicate 256 true)).code :=
  Eq.trans (show (record (List.replicate 257 true)).code = 7 from rfl)
    (show 7 = (record (List.replicate 256 true)).code from rfl)

#print axioms byCode
