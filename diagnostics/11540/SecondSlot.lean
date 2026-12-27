import Lean.Meta.InferType

namespace Third

mutual
  inductive A : Type where
    | wrap : B false true → A
  inductive B : Bool → Bool → Type where
    | hold : C n → B false true
  inductive C : Nat → Type where
    | nil : C 0
    | cons : A → C n → C (n + 1)
    | join : C n → C m → C (n + m)
end

open Lean Meta

-- Model the minor-premise query with the real C targets and a hypothetical
-- hard-coded choice of B. The malformed application is inspected only.
run_meta do
  let types ← inferArgumentTypesN 3 (mkConst ``A.brecOn [0])
  let unused := fun t => forallTelescope t fun vs _ => mkLambdaFVars vs (mkConst ``True)
  let a ← unused types[0]!
  let b ← unused types[1]!
  withLocalDeclD `motive types[2]! fun motive =>
    withLocalDeclD `n (mkConst ``Nat) fun n =>
      withLocalDeclD `xs (mkApp (mkConst ``C) n) fun xs => do
        let args := #[a, b, motive, n, xs]
        for (name, expected) in [(``B.brecOn, #[0, 2, 4]), (``C.brecOn, #[2, 4, 3])] do
          let minors ← inferArgumentTypesN 3 (mkAppN (mkConst name [0]) args)
          let arities ← minors.mapM fun branch => forallTelescope branch fun vs _ => pure vs.size
          unless arities == expected do
            throwError "{name} returned branch arities {arities}, expected {expected}"

end Third
