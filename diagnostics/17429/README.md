# When does `grind` need another ring check?

Under `x^2 = 1`, `grind` can use `f x = g (x^3)` to prove `f x = g x`. Give it the stronger hypothesis `∀ t, f t = g (t^3)` and it generates the needed instance but still fails. This survives both normalizer settings and `+distrib`.

[kdreagle's #17429](https://github.com/leanprover/lean4/issues/17429) already reports late E-matching terms, the effect of an unrelated equation, and a recheck experiment. These probes add the cube above, a case with **no new ring term** after the first scan, and two examples where an additional ring check can lose a proof. Codex (OpenAI) prepared and ran these diagnostics with AI agents. They have not been reviewed by a human.

## Run on stock Lean

Use Linux x86-64 and the [2026-12-26 nightly](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-26) (`7ce91483473c10498e939add51e96b26f0008bbb`). Run from this directory with that Lean on PATH.

```sh
lean --version
python3 check.py "$(command -v lean)"
```

The checker needs Python 3.10+ and the standard library. It verifies the source digests, error locations, diagnostic text, trace order, and axiom reports. It prints 12 OK lines and exits 0. The same checks passed with the [master build at c2d55cda](https://github.com/leanprover/lean4/commit/c2d55cda014646dd97e790743207ee6cdfb0f106). A future change to the behavior or diagnostic format may require updating the checks.

To inspect the diagnostics directly, run each command separately. Repeat with `-Dbackward.grind.normalizer=false` before the filename to switch from the default to the Sym normalizer.

```sh
lean -j1 -DElab.async=false Propagation.lean
lean -j1 -DElab.async=false Cost.lean
lean -j1 -DElab.async=false Proofs.lean
```

| File | Expected exit | What to look for |
| --- | --- | --- |
| [Propagation.lean](Propagation.lean) | 1 | Lines 11 and 17 fail. Lines 8 and 22 succeed. The checker also repeats this file with `+distrib`. |
| [Cost.lean](Cost.lean) | 1 | Line 11 reports maximum recursion depth. Line 21 reaches the default `ringSteps` threshold of 100000. The other four declarations succeed. |
| [Proofs.lean](Proofs.lean) | 0 | Four proofs without `grind`. Each axiom report is empty. Some unnecessary premises are omitted. |

## What distinguishes the cases

* **Late term.** The first ring scan processes `x^2 = 1`. In the early case it reduces `x^3` to `x` and reports the equality. In the late case E-matching supplies the instance and the ring solver registers `x^3` after that scan. No subsequent scan sees it.
* **Old terms.** Both arguments of `f` have already been scanned when `P x → R` makes `2 = 0` available. With `4*a*b = 0`, the queued polynomial has already vanished modulo 4. With `2*a*b = 0`, it is still in the basis when the constant constraint changes. It is requeued, reduces to zero, and a second scan identifies the arguments. Both seeds are redundant given `2 = 0`. Neither case registers another ring term after this instantiation.
* **Cost.** Adding `u*v = 1` makes a predicate-only proof hit the recursion limit on a sum of four variables raised to the 16th power. Disabling the ring solver restores success. In the second pair the first rule additionally produces `j*k = 1`. The later fact `u*v = w` still appears in the diagnostics, but the ring step limit has been reached. A single monomial `x^32` can be costly to reduce when `x*x = a+b+c+d`. The fourth-power control passes.

See [registration](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/Lean/Meta/Tactic/Grind/Arith/CommRing/Internalize.lean#L228-L237), [constant updates](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/Lean/Meta/Tactic/Grind/Arith/CommRing/EqCnstr.lean#L362-L374) and [the propagation loop](https://github.com/leanprover/lean4/blob/c2d55cda014646dd97e790743207ee6cdfb0f106/src/Lean/Meta/Tactic/Grind/Arith/CommRing/EqCnstr.lean#L559-L665). Adding an equation also changes the search state, so these examples alone cannot isolate the time spent rescanning. No patch or general performance claim is included.

## Attribution and terms

To the extent licensable, the original Lean files and Python checker here use the [MIT License](LICENSE-MIT). Retain its copyright and permission notice. Original documentation uses [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit Myles-Li, the title and the commit URL, and indicate changes. Lean and other third-party materials retain their own terms.
