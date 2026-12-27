# Why a successful rewrite can lose its suggestion

[Lean 4 issue 17531](https://github.com/leanprover/lean4/issues/17531) was reported by pbevin. To see the distinction on a standard Lean installation, run the following from this directory with [nightly-2026-12-27](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-27) on Linux x86-64. No Mathlib or modified compiler is needed.

```sh
lean --version
lean -j1 cases/Flip.lean
lean -j1 cases/Collision.lean
lean -j1 cases/Exposed.lean
```

All three files exit successfully. In [Flip](cases/Flip.lean) the first example reports a failed tactic, the second offers `rw [e] at h`. Both verify `h : Q`. In [Collision](cases/Collision.lean), the first suggestion advertises `P b` but the global theorem with that name gives `P a`. [Exposed](cases/Exposed.lean) checks the `expose_names` workaround for the shadowed local lemma. For the negative checks, run each command separately and expect exit 1.

```sh
lean -j1 cases/Pasted.lean
lean -j1 cases/Without.lean
lean -j1 cases/Regression.lean
```

[Pasted](cases/Pasted.lean) fails at `rule h`. [Without](cases/Without.lean) cannot use `0 + a = b` as `a = b`. [Regression](cases/Regression.lean) guards the actual information message and fails because the proposed edit is missing.

The four [recorded versions](records/history) can be checked offline with Python 3.10 or later. To regenerate one record, pass the absolute root of an extracted distribution. The runner checks the version, all four inputs, the selected diagnostics and the negative proof. A successful script exits 0 even though it expects one proof to fail.

```sh
python3 -B -X utf8 history.py records/history/*.json
python3 -B -X utf8 history.py /path/to/lean-4.38.0-rc1-linux > fresh.json
```

On v4.19.0, both examples in Flip yield suggestions. On v4.20.0-rc1, v4.37.0-rc2 and v4.38.0-rc1, only the second does. The [four-target control](cases/Matrix.lean) isolates `Nat.zero_add`. The [renamed report](cases/Reported.lean) preserves the `Nat.add_zero` example and its manual proof.

Codex produced and ran these checks. No human review has been performed. To the extent rights are held, original code uses the [MIT license](LICENSE-MIT) and this text uses [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Attribute “Checking local rewrite suggestions in Lean 4, issue 17531, 2026-12-27” and identify modifications. The reported examples and Lean diagnostics retain their original rights. The [Lean license](Lean-LICENSE) is included.
