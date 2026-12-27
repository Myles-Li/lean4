# What the Lean proof covers

The [registration model](../model/Projection.lean) establishes a property of a fixed list
of calls with known scopes. The [additional check](ProjectionAudit.lean) compares its
configuration result with a batch reader that skips extra calls directly. It also checks
the runtime map on success. A test that changes just one hidden default value demonstrates
why checking the second map adds a real constraint.

## Connection to the implementation

Codex compared the four cases in `Projection12732.update` with `registerOptionCore` in the
[experimental change](../fix/lean-12732.patch), file `src/Lean/Data/Options.lean`.
This comparison used source inspection. Lean checked the pure definitions.
There is no verified translation from the mutable implementation.

| Input | Pure transition and corresponding implementation behavior |
|---|---|
| Extra call, key already present in the full map | Keep both maps. The implementation returns false. |
| Extra call, key missing from the full map | Add the key and declaration to the full map. Save the preceding configuration view. |
| Ordinary call, key already configurable | Stop with the key. The implementation raises a duplicate-option exception. |
| Ordinary call, key absent from the configuration view | Write the declaration to the full map, replacing any extra entry. Update the separate configuration map if present. Otherwise the full map remains the configuration view. |

The model's `Maps.saved` corresponds to `OptionRegistry.configurable?`. Both default to the
full table when the separate table is absent. The model's `Call.extra` records the value that
the implementation reads from `serverOnly` at registration time.

## Checked claims

* `Projection12732.project_run` equates the editor's configuration result to that of the
  original registration rule on the subsequence of ordinary calls. Equality in
  `Except Name OptionDecls` compares the final table or the first failing key.
* `Audit12732.accept` expresses the same result against a second batch specification, with
  the skip decision in the recursion. Its proof uses the first theorem and proves the
  connection between filtering the list and skipping calls.
* `Audit12732.check_both` proves the configuration result and the runtime map together
  by induction over the list. On success the latter equals an ordered fold over all calls,
  where only an extra call that collides with an existing entry is skipped. The failure result
  contains just the first duplicate key. No final map is asserted after a failure.

All three theorems quantify over arbitrary finite lists and initial maps. They require
no uniqueness of keys or agreement between declarations under one key. They compare
actual `Lean.OptionDecls` values using Lean's own map operations. They do not establish
independent tree-map semantics, the original diagnostic's location, or the Boolean result
of an individual registration.

## Assumptions and limits

For this comparison to describe two real executions, they must start with corresponding
configuration views. The ordered, filtered list must describe the batch calls, including
their declarations and which calls actually occur. Initialization must be active and the
operations must be serialized. Duplicate exceptions are terminal for the modeled run.
Initializers may otherwise branch on other state, throw, catch exceptions, or run in
different orders. The proof has no model of module traversal, native entry points, plugins,
snapshot restoration, trace inheritance, callbacks, concurrent IO or worker lifetime.
In particular, it does not establish that any call was classified correctly. The
experimental order and runtime checks in [the audit](README.md) address some of these
questions on concrete inputs.

## Negative controls

The harness keeps the theorem statements and their proofs fixed and changes one
update expression in memory. The first mutation also breaks the original projection
theorem. The second leaves that theorem valid but violates the new two-map claim.
In the following table each cell gives the observed configuration and runtime values
for a single key. The test uses a hidden Boolean default of false and a visible natural
number default of 9. The last column uses two genuine visible registrations.

| Update | Hidden alone | Hidden then visible | Visible then hidden | Visible twice |
|---|---|---|---|---|
| Original | absent / Bool | Nat / Nat | Nat / Nat | duplicate |
| Leak a fresh hidden key into the saved map | Bool / Bool | duplicate | Nat / Nat | duplicate |
| Write 9 as the raw hidden default | absent / Nat | Nat / Nat | Nat / Nat | duplicate |

These concrete evaluations distinguish semantic failures from a change that merely disrupts
a proof tactic. Both failing checks reach the fresh extra-key case. Diagnostic output from
those failed elaborations can mention `sorryAx`. They are expected failures and their
declarations were never exported for acceptance.

## Replay

Run from this directory with Linux, Python 3.10 or newer and a trusted Lean prefix that
contains `lean`, `leanexport` and `leanchecker`.

```sh
python3 -B projection.py "$stock" --work ./scratch --out local-projection.json
```

[projection.py](projection.py) checks that the reviewed `Options.lean` diff is unchanged,
compiles both original files with warnings treated as errors,
checks the axiom lines, exports the three declarations, and runs
`leanchecker --from-export`. The harness then checks the combined source, the two altered
copies and the restored source through standard input. Temporary build products and the
export are removed on exit. The [record](projection-final.json) contains source and patch digests,
arguments, exit codes, diagnostics, and the export size and digest.

On the unmodified Linux stage-1 build of
[`10a199ed`](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e),
the three declarations compiled and replayed successfully in the Lean default kernel.
Each reported exactly `propext`, `Classical.choice`, and `Quot.sound`. The two altered runs
returned 1 at the intended proof steps. The restored run returned 0 and matched the first
clean output. This is a second kernel run using Lean's own implementation.
