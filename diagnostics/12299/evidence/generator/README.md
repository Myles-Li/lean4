# A paired check of slice goals and the types left by simp

An old equation can remain provable even if the corresponding proof script
breaks. For example, after `simp at h`, `exact h` may still expect a redundant
`List.take`. The frozen tests track both outcomes. See the
[protocol](PROTOCOL.md) and [input hashes](freeze.json). The development
and held batches each include four deliberately false controls in addition
to their true equations and one-sided probes.

## Replay

Use Python 3.10 or newer with the standard library, and the Lean binaries
for the two environments being compared. Start here with a clean library
search path. Use a fresh output file for each run. For example, with
`OLD` and `NEW` set to executable paths for two builds, run

```sh
python3 -B cases.py
python3 -B run.py dev --lean "$OLD" --out old.json
python3 -B run.py dev --lean "$NEW" --out new.json
python3 -B run.py dev --compare old.json new.json
python3 -B run.py dev --emit attempts
python3 -B run.py dev --emit validity
```

Use `held` in place of `dev` for the held batch. The TSV output from
`--compare` includes every gain and loss by declaration name. A negative
row counts false claims accepted, so a zero in that row is desirable.
The standalone score after a single run shows the same build in both columns.
The JSON reports include full Lean messages, argument lists, input hashes,
versions, exit codes and statuses. They distinguish open goals and a
mismatch between the actual and expected hypothesis types.

Each run starts three independent Lean processes with `-j1 --stdin --json`.

1. The proof file built by [certify.py](certify.py) proves each statement,
   replacing false controls by their negations. Explicit `rw`, `simp only`
   and named lemmas suffice on the true equations. The negative checks use
   `decide`. This file must exit 0.
2. The unchanged test file attempts each declaration. It must exit 1,
   since this file includes false claims. Unexpected diagnostics, tool
   failures and missing end markers stop scoring.
3. Only successes from step 2 are replayed in a new file, with no failed
   declarations. This file must exit 0. Steps 1 and 3 require an explicit
   axiom report for every named proof. The reports here use at most
   `propext`, `Classical.choice` and `Quot.sound`.

No local attributes are injected unless `--local-trim` is supplied. That
flag is available only for the separate explorations on the development
batch. It adds declarations above the unchanged test cases. The extra
declarations and the complete resulting input can be inspected with
`--emit attempts`.

## Development observations

The 72 equations come from nine families of eight cases. They cover bounds,
array producers, fully expanded extract syntax, explicit old suffix forms,
optional indexing, sizes, round trips, vector conversion and mixed extracts.
The two groups of eight type probes and the four false controls are excluded
from the 72. Every configuration below rejected all four false claims.

| Build or exploratory rules | Equations closed / 72 | Gained | Lost | Short type / 8 | Previous type / 8 |
|---|---:|---:|---:|---:|---:|
| [March 5 nightly](development-0305.json) | 26 | — | — | 0 | 8 |
| [PR snapshot](development-12703.json) | 39 | 26 | 13 | 8 | 0 |
| [December 26 nightly](development-nightly.json) | 26 | — | — | 0 | 8 |
| [only](development-only.json) | 23 | 1 | 4 | 8 | 0 |
| [only-post](development-only-post.json) | 27 | 1 | 0 | 8 | 0 |
| [post](development-post.json) | 37 | 16 | 5 | 8 | 0 |
| [pre](development-pre.json) | 45 | 20 | 1 | 8 | 0 |
| [narrow](development-narrow.json) | 45 | 19 | 0 | 8 | 0 |
| [bound](development-bound.json) | 46 | 20 | 0 | 8 | 0 |
| [protected](development-protected.json) | 46 | 20 | 0 | 8 | 0 |

The first pair compares the March 5 nightly at
[`333ab1c6`](https://github.com/leanprover/lean4/commit/333ab1c6f0ce11f33551d6a736054cb72812cad9)
and the prebuilt [`035baff7`](https://github.com/leanprover/lean4/commit/035baff73b4071e9dfd7c70810fe85a274ab3080)
from datokrat's [PR #12703](https://github.com/leanprover/lean4/pull/12703).
This comparison describes two snapshots. The PR changes the intended
normal form of extract more broadly. It closes all eight mixed-extract
cases and all eight size cases. It loses all eight comparisons against
fully expanded array extracts, four against explicit old suffixes, and
`dev_007` at `a.size + 1`.

The other rows compare against the December 26 nightly at
[`7ce91483`](https://github.com/leanprover/lean4/commit/7ce91483473c10498e939add51e96b26f0008bbb).
Each exploratory row uses a fresh invocation on that same nightly.

- `only` and `only-post` add just the array-specific rule removing the
  redundant take, before or after simplifying children respectively.
  The early rule loses four old suffix equations (`dev_021`, `dev_031`,
  `dev_041`, `dev_051`). The late rule retains all four. Both close the
  same new optional-indexing case (`dev_032`).
- `post` rewrites both array conversions before visiting children and
  removes the redundant suffix take afterwards. It loses four earlier
  successes on explicit old suffixes from push, reverse, map and list
  conversion. The producer has already been simplified when the
  suffix rule gets a chance to match.
- `pre` also removes the redundant take before visiting children.
  Only `dev_007` regresses. The ordinary array rules can use
  `Array.extract_of_size_lt` on `a.take (a.size + 1)`. Rewriting to a list
  first leaves `List.take (a.size + 1) a.toList`.
- `narrow` restricts the early take conversion to an array extract as its
  input. This also matches nested take and drop via definitional equality.
  It preserves `dev_007` and misses the new success on `dev_059`, a repeated
  take over an append.
- `bound` adds a pre-rule to `pre` for `List.take m u.toList` if
  `u.size < m`. The `protected` variant also rewrites
  `List.take (u.size - 1) u.toList` to `u.toList.dropLast`. Neither variant
  resolves the vector or round-trip groups. Even the larger variants
  close only two of eight mixed-extract cases.

For example, with `NIGHTLY` pointing at the December binary, run

```sh
python3 -B run.py dev --lean "$NIGHTLY" --local-trim pre --out local.json
python3 -B run.py dev --compare development-nightly.json local.json
python3 -B run.py dev --compare development-0305.json development-12703.json
"$NIGHTLY" -j1 Overlap.lean
python3 -B adjacent.py --lean "$NIGHTLY" --explore --out adjacent.json
```

## Opt-in strategy on stock Lean

[scoped.py](scoped.py) compiles a byte-for-byte copy of the supplied
`ArraySlice.lean` in a temporary directory. It imports the result and runs
`open scoped ArraySlice`. The first check keeps the ordinary proofs intact,
including the shape tests. The second check replaces only the tactic in the
equations and four negative controls with `simp_array_slices`. Shape probes
are outside this second test because the tactic operates on goals. Both
checks separately replay successes and print the axioms of the four helper
lemmas and the replayed declarations. Use an absolute path to the compiler
and the corresponding stock report.

```sh
python3 -B scoped.py --lean "$NIGHTLY" --base development-nightly.json \
  --module ../fix/staged/ArraySlice.lean --out scoped.json
```

With [the staged tactic](../fix/staged/ArraySlice.lean), the
[December development run](scoped-staged-nightly.json) gives the same ordinary
outcomes on all 92 cases, including all eight previous-type probes.
The message severity, kind, text and line after accounting for the two
extra import and scope lines also match. The tactic itself closes 54/72
true equations, gaining 28 and losing none. It rejects all four false
equations. The remaining gaps are six mixed extracts, four size equations
and eight vector conversions. The [initial revision](ArraySliceInitial.lean)
and [intermediate revision](../fix/ArraySlice.lean) closed the same goals
in the [first run](scoped-initial.json) and [second run](scoped-nightly.json).
The staged tactic changed the failure diagnostic from unsolved goals to
no progress in eleven true and two false cases. Use the corresponding
source as `--module` to repeat each development check.

## Frozen inputs for the library comparison

The following SHA-256 values identify the candidates before running the held
batch. The standalone module is evaluated on the stock library.

| Candidate | SHA-256 |
|---|---|
| Late suffix rule | `672b5293c5449abc4579bc611f19a42051e29c3ae47ae6fd122bcf9c572e4928` |
| Narrow three-rule patch | `a232f53a59d9e89a39b8a64d2f5f64c9fc2ec683d17171cdf254f4444500d4de` |
| Intermediate scoped module | `95f805b6a33827c15ce38d4bbb3194503a803f618a94cc431a91a187250c32fc` |
| Preferred staged module | `fc86fd89cc3a049720a39765e4bd01ea24e9a0abec2d3bff85f92b6c75e5c1d4` |

## Built library and held results

The stage1 builds start at
[`10a199ed`](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e).
The source archive build reports `4.39.0-pre` without a commit in
`lean --version`. The [preparation script](../../build/prepare.sh)
checks the source hash. The held tests were first run after freezing the
two library changes and the staged tactic. No inputs were replaced.

| Build or tactic | Dev / 72 | Dev gain | Dev loss | Held / 80 | Held gain | Held loss |
|---|---:|---:|---:|---:|---:|---:|
| Stock | [26](dev-stock.json) | — | — | [31](held-stock.json) | — | — |
| Late suffix patch | [27](dev-suffix.json) | 1 | 0 | [31](held-suffix.json) | 0 | 0 |
| Narrow patch plus ByteArray migration | [45](dev-narrow.json) | 19 | 0 | [45](held-narrow.json) | 22 | 8 |
| Scoped tactic on stock | [54](dev-staged.json) | 28 | 0 | [57](held-staged.json) | 26 | 0 |

The narrow build includes [one additional proof change](../../compat/bytearray.patch)
in `ByteArray.append_eq_fastAppend`. It explicitly supplies
`List.drop_eq_nil_of_le` to that proof. This leaves the three proposed
rules unchanged. The migration patch SHA-256 is
`14715048a9d751856500d8d8ba24a3ce919352843ce078125fa1739e3572f2ea`.
The [case table](matrix.tsv) and replay logs refer to this migrated build.
The first attempt at the three-rule library change required that migration.

On **each** of the two batches, both global changes switch all eight
one-sided type checks to the requested short type, losing all eight exact
matches at the old type. All three builds reject all four false claims per
batch. The late rule gains `dev_032` and retains every earlier true-equation
success in these batches. Its short-type success gives no guarantee that
other users of the old expression continue to work.

The eight lost goals under the narrow patch are exactly the eight held
round trips. A [reduced example](RoundTrip.lean) needs only
`((a ++ b).drop i).toList.toArray = (a ++ b).drop i`. The unmodified build
and the late suffix build close this with `by simp`. The narrow build
leaves a list equation relating a drop over append to two separate slices.
Changing just the drop to a take works on all three. The direct proof
`Array.toArray_toList` checks without axioms for the drop case. See the
[diagnostics and build hashes](roundtrip.json). This example was minimized
after observing the losses and adds no independent cases.

For the library comparison, set `STOCK`, `SUFFIX` and `NARROW` to the
absolute paths of the three corresponding stage1 binaries. Use the same
commands with `dev` to repeat the development check.

```sh
python3 -B run.py held --lean "$STOCK" --out old-held.json
python3 -B run.py held --lean "$SUFFIX" --out suffix-held.json
python3 -B run.py held --lean "$NARROW" --out narrow-held.json
python3 -B run.py held --compare old-held.json suffix-held.json
python3 -B run.py held --compare old-held.json narrow-held.json
python3 -B scoped.py --lean "$STOCK" --base old-held.json \
  --module ../fix/staged/ArraySlice.lean --out scoped-held.json
python3 -B matrix.py | cmp - matrix.tsv
"$STOCK" -j1 --stdin --json < RoundTrip.lean
"$SUFFIX" -j1 --stdin --json < RoundTrip.lean
"$NARROW" -j1 --stdin --json < RoundTrip.lean  # expected exit 1
```

The staged tactic gained three held bounds, all eight indexing equations,
five explicit suffix equations, all eight producer equations, one mixed
extract and one vector equation. The last two gains, `held_015` and
`held_016`, end in taking and then dropping the same number of elements.
[EmptySuffix.lean](EmptySuffix.lean) [checks](empty-suffix.log) that the
inputs to this last pair of operations may even be unrelated. These two
successes give no evidence for general vector or extract conversion. Also,
the eight held round trips already close on stock. Both the input array
and the slice expressions differ from the development round trips.

Ordinary `simp` after importing and opening the staged module had exactly
the stock outcomes and diagnostics on the 92 development and 100 held
cases. This includes both sets of shape probes and all controls. The
tactic rejected all four false equations in each batch. The separate
one-sided probes do not use the tactic.

## Later experiment using existing lemmas

The [DirectSlices tactic](../../compat/DirectSlices.lean) was designed after
both batches had been evaluated. Its **new** challenge was the separately
frozen [extra batch](extra/RESULTS.md). That record also describes a
single missing rewrite in the original extra validity certificate, corrected
before scoring. Neither earlier batch was changed.

| Batch | Stock closure | Staged tactic | DirectSlices | DirectSlices gains and losses vs stock |
|---|---:|---:|---:|---|
| Development | 26/72 | 54/72 | [72/72](dev-direct.json) | 46 gained, 0 lost |
| Earlier held | 31/80 | 57/80 | [80/80](held-direct.json) | 49 gained, 0 lost |
| Additional contexts | 4/36 | 34/36 | [36/36](extra/direct.json) | 32 gained, 0 lost |

The driver compiled the frozen module from source, imported it and opened its
scope. The ordinary `simp` proofs and diagnostics matched stock on 92/92,
100/100 and 40/40 cases respectively. The separate `simp_via_list` run
excluded one-sided type probes and rejected the four false claims in every
batch. See [each case](direct-matrix.tsv). The rows count correlated syntactic
examples. They give no general completeness or performance guarantee.

To reproduce these later runs on the unpatched stage1 executable, set
`STOCK` to its absolute path. For the additional contexts see
[the extra instructions](extra/RESULTS.md).

```sh
python3 -B direct.py dev --lean "$STOCK" --base dev-stock.json \
  --module ../../compat/DirectSlices.lean --out dev-direct-replay.json
python3 -B direct.py held --lean "$STOCK" --base held-stock.json \
  --module ../../compat/DirectSlices.lean --out held-direct-replay.json
python3 -B direct_matrix.py | cmp - direct-matrix.tsv
```

## Two follow-up diagnostics

[Overlap.lean](Overlap.lean) lists the same two `simp only` rules in
both orders and reports the type of the simplified hypothesis through
`exact`. On the [nightly trace](overlap-nightly.log), the extract theorem
matches `(a.drop i).toList` even with no rule explicitly rewriting drop.
Reversing the order of the two ordinary arguments still gives an extract.
Marking the direct rule with `↓` gives the short form in either order.
This isolates a second source of overlap beyond simplifying the child first.

[adjacent.py](adjacent.py) was designed **after** finding the regression on
`dev_007`. It asks for a take at the input's own size and one on either
side. Inputs are `a`, `a.take i`, `a.drop i` and `a.extract i j`. The target
at size minus one is the list of the popped input. See the
[nightly run](adjacent-nightly.json).

| Rules | Closed / 12 | Lost from the 8 original successes |
|---|---:|---|
| Default | 8 | — |
| narrow | 6 | One extra element on a prefix, plus all three nested pop equations |
| pre | 4 | One extra element on the plain array and prefix, plus all four pop equations |
| bound | 8 | All four pop equations |
| protected | 12 | None in this follow-up |

Equal totals can hide losses. The tests were selected to expose interactions,
and the larger rule sets were developed using those examples. The results
support no general guarantee of compatibility, termination or running time.
The rule proposal in [cmlsharp's original issue](https://github.com/leanprover/lean4/issues/12299)
and the existing [Batteries lemma](https://github.com/leanprover-community/batteries/blob/3424b3f227fd2cd7257cfb26a7f5ad44a6c0a470/Batteries/Data/Array/Lemmas.lean#L47-L49)
predate these tests. The additional material here comprises generated
tests, controls, comparisons and failure cases. AI-assisted, without
human review.
