# An independent check of the normal form and old proofs

Run [14 direct probes](Direct.md) for a quick comparison. See also the
[matched PR comparison](PR.md) and the [small-import regression](Imports.md)
that remains hidden under the full Init import.

[cmlsharp's issue](https://github.com/leanprover/lean4/issues/12299) asks which
expression remains after simplification. A two-sided equality can pass with
either answer. In [Checks.lean](Checks.lean), the first two probes put the same
array expression under an arbitrary predicate. They simplify a hypothesis
once with `simp at h` and require the resulting type to match one of two
expressions syntactically with `guard_hyp h :ₛ`. The goal and predicate are
never rewritten. The other two structural checks cover take and drop followed
by take.

Run from this directory with a pinned Lean binary and its matching Init.
The scripts use only the Python 3.9+ standard library. Set `LEAN_PATH` only
when a comparison explicitly calls for a separate library.

```sh
python3 -B review.py "$STOCK" stock
python3 -B legacy.py "$STOCK"
"$STOCK" -j1 Migration.lean
python3 -B review.py "$PATCHED" candidate
"$PATCHED" -j1 Migration.lean
```

[review.py](review.py) sends the prelude and each marked case to a fresh
`lean -j1 --stdin` process. Running the collection directly as one file
will raise intentional errors. The script checks the two shape outcomes,
the follow-up rewrite and its repair, an invalid interval generalization,
a concrete counterexample and a size control. The seven cases named
`legacy-*` are observations. The script records their diagnostics without
imposing a minimum number of successes. All 16 case inputs were written
before testing a candidate. These are deliberately selected examples,
independent of the bounded enumeration of take and drop chains. They
became development tests when circulated to the patch author.

[Contract.lean](Contract.lean) requires both direct conversions, two
mixed chains and the long equality for every array and pair of natural
numbers. Each conjunct uses plain `simp`. The checker accepts only a
successful elaboration with no evidence of a proof hole and checks the
reported axioms against `propext`, `Classical.choice` and `Quot.sound`.
It then replaces the answer by one requiring an extra `i ≤ xs.size`
hypothesis in memory, checks rejection at the fixed claim, and repeats the
original check. A failed elaboration can print `sorryAx` during error
recovery. Such a run is never treated as a proof. This is a Lean type
check with an intentionally weaker answer, without Comparator or a second
kernel.

## Why the last rule also has a phase

On [stock 7ce91483](https://github.com/leanprover/lean4/commit/7ce91483473c10498e939add51e96b26f0008bbb)
the three successful legacy cases involve `push`, `map` and a list converted
to an array. Each compares the converted suffix with a take of its full
remaining length. The other four use nested drop, nested take, extract and
append. [Legacy.lean](Legacy.lean) and [legacy.py](legacy.py) keep two
pre-order conversion rules fixed and vary the rule for redundant take.

| Local rules | Closed out of seven | Previously passing cases lost out of three |
|---|---:|---:|
| Stock, no additions | 3 | 0 |
| Post-order array rule | 0 | 3 |
| Pre-order array rule | 6 | 1 |
| Pre-order list rule | 1 | 2 |
| Both pre-order rules | 7 | 0 |
| Pre-order rule with a length equality premise | 6 | 0 |

The post-order rule can miss when the array has already become a different
term. The pre-order array rule can still miss the right side
`(l.drop i).take (l.length - i)`, which contains no array syntax. A rule
on arbitrary lists changes the scope of the patch. The conditional version
missed the extract example. These are local attribute experiments on
a cached nightly. See [raw baseline](cached.json) and [local variants](local-trim.json).

One constructed script performs `rw [List.take_of_length_le (by simp)]` after
`simp`. If `simp` has already eliminated the take, the rewrite loses its
target. [Migration.lean](Migration.lean) specifies the old expansion
explicitly for that proof and for the list example. The normal form and
acceptance claim do not imply that every tactic script remains compatible.

The tests and this review were generated and run by Codex. They provide
an AI cross-check. No human review is claimed.

## Installed mainline variants

All three comparisons use builds from the pinned source. A adds one
post-order trim. B uses the early suffix and trim rules plus an early
take on extracts. It also needs the [ByteArray proof migration](Imports.md).
Run `review.py` with the `stock`, `observe` and `candidate` arguments for
stock, A and B respectively. Each row below reuses exactly the same input
bytes across builds.

| Probe | [Stock](stock-checks.json) | [A](suffix-checks.json) | [B](narrow-checks.json) |
|---|---|---|---|
| Short suffix after simplifying a hypothesis | fail | pass | pass |
| Take after drop in that context | fail | fail | pass |
| Seven long right sides | 3/7 | 3/7 | 6/7 |
| Rewrite a remaining take after ordinary simp | pass | fail | fail |
| Same script with an explicit expansion | pass | pass | pass |
| Conjunction in Contract.lean | fail | fail | pass |

B gains four of the seven long forms and loses the old success on
`List.toArray`. Its proof of the conjunction passed, the extra premise
was rejected and the restored proof passed again. The 24 additional
examples in [PR12703.lean](PR12703.lean) had the same pass/fail outcomes
in all three runs of `pr.py`. See the [stock](stock-extra.json),
[A](suffix-extra.json) and [B](narrow-extra.json) logs. Both proof
migrations in Migration.lean also passed in all three.

## Checking the stock package

[archive.py](archive.py) reads a text-only ZIP, checks its member names,
inventory, file digests and relative Markdown links, and tries four altered
inventories in memory. Its scan for local data uses a short list of patterns.
It does not check remote links or determine rights to third-party materials.

With a trusted stock package, use [check_stock_zip.py](check_stock_zip.py)
on Linux with Python 3.10+, `sha256sum` and a writable scratch directory.
Set `ZIP` to the path to the separate stock ZIP, `DIGEST` to its SHA-256
and `LEAN` to the absolute executable path. The second command executes
code in the archive, including its test driver.

```sh
python3 -B archive.py "$ZIP"
python3 -B check_stock_zip.py "$ZIP" "$DIGEST" "$LEAN" stock "$SCRATCH"
```

The [stock build receipt](stockzip-main.json) records checks of the README
commands for both tools and the verbatim Lean snippet. The 14 Direct probes
produced the same diagnostics before import, after importing and opening the
first tool, and after importing and opening both, with the file name
normalized. The second tool also ran in isolation on a mixed extract.
In the `pop` example the second tool alone left an unsolved goal and the
first tool closed it. A separate binary enumeration checked 62 words,
and the same verifier checked all 25 boundary statements from the package.
The 87 named proofs reported `propext` alone or alongside `Classical.choice`
and `Quot.sound`. These counts reuse development inputs. Replacing
`stock` with `A` or `B` limits the behavioral checks to Direct and End on
that installed variant, without injecting local declarations into Direct.
The `pr` profile runs only Direct. See the [A](stockzip-A.json),
[B](stockzip-B.json) and [PR](stockzip-pr.json) records. The mainline
source build does not embed a commit in its version string. Use the
recorded `Init/Data/Array/Lemmas.olean` digest to distinguish its variants.
