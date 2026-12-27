-- SPDX-License-Identifier: MIT
import Plausible
open Plausible Plausible.Decorations

structure Gauge where
  Input : Type
  threshold : Input → Nat

def runSeed (seed : Nat) (p : Prop) (q : DecorationsOf p := by mk_decorations) [Testable q] :=
  Testable.checkIO q { randomSeed := some seed, numInst := 8, maxSize := 32 }

def mixed (seed : Nat) (limit : Nat) :=
  runSeed seed (∀ (x1 : String) (x2 : Nat) (x3 : String) (x4 : Nat) (x5 : String) (x6 : Nat) (x7 : String) (x8 : Nat), x1.length + x2 + x3.length + x4 + x5.length + x6 + x7.length + x8 ≤ limit)

def viaGauge (seed : Nat) (g : Gauge) (a : g.Input) := mixed seed (g.threshold a)
