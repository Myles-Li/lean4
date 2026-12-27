-- SPDX-License-Identifier: MIT
-- A model of the two printed output shapes, independent of the simplifier.
namespace SliceGrowth

inductive Index
  | arg (j : Nat)
  | len
  | add (x y : Index)
  | sub (x y : Index)
  | lower (x y : Index)

def Index.eval (idx : Nat → Nat) (n : Nat) : Index → Nat
  | .arg j => idx j
  | .len => n
  | .add x y => eval idx n x + eval idx n y
  | .sub x y => eval idx n x - eval idx n y
  | .lower x y => min (eval idx n x) (eval idx n y)

-- Fixed costs from the instantiated Expr forms for Nat, including implicits.
def Index.nodes : Index → Nat
  | .arg _ => 1
  | .len => 5
  | .add x y | .sub x y => 15 + nodes x + nodes y
  | .lower x y => 7 + nodes x + nodes y

-- k denotes k+1 successive drops. Each arg stands for an independent variable.
def start : Nat → Index
  | 0 => .arg 0
  | k+1 => .add (start k) (.arg (k+1))

def stop : Nat → Index
  | 0 => .len
  | k+1 => .lower (.add (start k) (.sub (stop k) (start k))) (stop k)

def shortNodes (k : Nat) := 5 + (start k).nodes + 5
def longNodes (k : Nat) := 5 + (Index.sub (stop k) (start k)).nodes + shortNodes k

def chain {α : Type} (xs : Array α) (idx : Nat → Nat) : Nat → Array α
  | 0 => xs.drop (idx 0)
  | k+1 => (chain xs idx k).drop (idx (k+1))

-- Freeze the target before supplying its witnesses.
def CostClaim : Prop := ∀ k : Nat,
    longNodes k + 39 = 38 * 2 ^ (k+1) ∧ shortNodes k + 5 = 16 * (k+1)

def MeaningClaim : Prop := ∀ {α : Type} (xs : Array α) (idx : Nat → Nat) (k : Nat),
    let val := Index.eval idx xs.size
    (chain xs idx k).toList = List.drop (val (start k)) xs.toList ∧
      List.take (val (stop k) - val (start k)) (List.drop (val (start k)) xs.toList) =
        List.drop (val (start k)) xs.toList

theorem stop_eq (idx : Nat → Nat) (n k : Nat) : (stop k).eval idx n = n := by
  induction k with
  | zero => rfl
  | succ k ih =>
    simp only [stop, Index.eval, ih]
    omega

theorem sizes : CostClaim := by
  intro k
  induction k with
  | zero => decide
  | succ k ih =>
    simp only [longNodes, shortNodes, stop, start, Index.nodes, Nat.pow_succ] at ih ⊢
    omega

theorem meaning : MeaningClaim := by
  intro α xs idx k
  dsimp only
  constructor
  · have one (ys : Array α) (i : Nat) : (ys.drop i).toList = ys.toList.drop i := by
      rw [Array.drop_eq_extract, Array.toList_extract]
      exact List.drop_eq_extract.symm
    induction k with
    | zero => exact one xs (idx 0)
    | succ k ih =>
      rw [chain, one, ih, List.drop_drop]
      rfl
  · rw [stop_eq]
    exact List.take_of_length_le (by simp)

#print axioms sizes
#print axioms meaning

end SliceGrowth
