# One runtime path, many specializations

[paulbutcher reported the Plausible regression](https://github.com/leanprover/lean4/issues/16723).
[hargoniX reduced it and pointed out the different signatures](https://github.com/leanprover/lean4/issues/16723#issuecomment-7545988937).
Here each level takes exactly one of two branches at runtime. On unmodified Lean the depth-6 file generates **253** new specializations. Changing two occurrences of `d.item` to `Nat` on one line reduces this to **19**. At depth 12 that change takes the file from the default heartbeat limit to success.

## Reproduce on stock Lean

Use [nightly-2026-12-26 for Linux x86-64](https://github.com/leanprover/lean4-nightly/releases/tag/nightly-2026-12-26)
([7ce914834](https://github.com/leanprover/lean4/commit/7ce91483473c10498e939add51e96b26f0008bbb)).
Put its `bin` first on `PATH` and run from this directory with an empty `LEAN_PATH`. No Lake project or dependencies are needed.

```sh
export LEAN_NUM_THREADS=1
lean --version
lean -j1 -DElab.async=false -Dcompiler.postponeCompile=false Tree12.lean  # expect exit 1
python3 check.py --out original
diff -u original/Tree12.lean original/Fixed12.lean  # one changed line
```

`check.py` uses Python 3.10+ and prints the observations. Use a fresh output directory. `--emit inputs` only writes the cases. For a manual count, run the following for `Tree6` and `Fixed6`.

```sh
lean -j1 -DElab.async=false -Dcompiler.postponeCompile=false -DmaxHeartbeats=0 \
  -Dtrace.Compiler.specialize.step=true -Dtrace.Compiler.result=true original/Tree6.lean > trace.txt 2>&1
grep -Fc '[Compiler.specialize.step] new: ' trace.txt
```

The input always uses `numbers`, where `item` reduces to `Nat`. Both versions at seed `s` capture `s + 3 * (s % 2)` and continue with `s + 1`. The last function adds every capture to the final seed. Both branches stay in the source. The runtime choice depends on the seed.

Group the new `runJob` names by the number of `runJob._at_.` components. Tree6 gives 1, 2, 4, 8, 16, 32, 64. Fixed6 gives seven ones. To see the keys, replace `-Dtrace.Compiler.result=true` above with `-Dtrace.Compiler.specialize.candidate=true -Dpp.funBinderTypes=true`. The 64 terminal keys in Tree6 cover every combination of six `Nat` or `lcAny` binders.

| Input | Stock | b7r6's guard |
|---|---:|---:|
| Tree6 | 253 (127) | 19 (7) |
| Fixed6 | 19 (7) | 19 (7) |
| TreeRev6 | 253 (127) | 253 (127) |
| Primed6 | 253 (127) | 144 (70) |
| Tree12 | limit | ok |
| Fixed12 | ok | ok |
| TreeRev12 | limit | limit |
| Tree13 | limit | ok |
| Primed13 | limit | limit in `tree` |

Counts are **file-wide** `new:` events, with the `runJob` subset in parentheses. Depth 6 alone uses an unlimited budget for tracing. The larger inputs use the default 200,000 heartbeats without tracing. A limit means exit 1 with a deterministic timeout. The place where Lean checks the budget can vary. On stock, Primed13 reports the limit at both declarations. Val8 also reports the resulting failure to compile its wrapper. These counts differ from the original report's distinct final declarations. They give no asymptotic bound. Unmodified [c2d55cda0](https://github.com/leanprover/lean4/commit/c2d55cda014646dd97e790743207ee6cdfb0f106) also gave 253 and 19, and the same Tree12/Fixed12 split.

## Why try a cache hit?

[b7r6's proposal](https://github.com/leanprover/lean4/pull/17336) already describes order dependence and potential lost optimizations. These probes show when those risks change the outcome.

* `TreeRev` swaps the two arms and complements the parity test. The compiler visits the less precise case first. With the guard, the depth-6 count goes back to 253 and depth 12 hits the limit.
* `Primed` prepends a separate, uncalled declaration for one child. The text of `tree` stays identical. At depth 6 with the guard, `prime` creates 16 specializations and `tree` creates 128. The latter gets one exact hit on `runJob._at_.prime.spec_0`. The [exact hit returns before the local shape check](https://github.com/b7r6/lean4/blob/5352f174ea57ffd96e95cadeda99b9d3850c8725/src/Lean/Compiler/LCNF/Specialize.lean#L405-L447), so this hit does not register a concrete shape. The less precise sibling still gets specialized. At depth 13 `prime` succeeds and the unchanged `tree` times out on line 38. This is a same-module test. The hit itself is valid.
* `Fixed6` and `Tree6` both give 19 with the guard, for different reasons. The former gets six exact hits. The latter skips six imprecise variants and leaves the original calls in place during specialization.

## Optional matched comparison

Use the same nightly for all three builds. The driver adapts [Myles-Li’s MIT-licensed frontend](https://github.com/Myles-Li/lean4/blob/6ecda06206ee96d8e858a7075d423b88f9cddf4b/diagnostics/17527/experiment/Frontend.lean) to use a file, compiler options and optional C output. It links one recompiled `Lean.Compiler.LCNF.Specialize` with the release libraries, provides its matching module files and runs `Lean.shellMain` with one thread. This isolates the pass without a full bootstrap. The script checks the source digests. The two b7r6 revisions gave identical pass objects and results here.

```sh
m=src/Lean/Compiler/LCNF/Specialize.lean
curl -fsSL "https://raw.githubusercontent.com/leanprover/lean4/7ce91483473c10498e939add51e96b26f0008bbb/$m" -o stock.lean
bash build.sh stock.lean stock
python3 check.py --driver stock/driver --out baseline
for rev in 7aad4c4bfbea310458f192cd531a9473a6c868fc 5352f174ea57ffd96e95cadeda99b9d3850c8725; do
  curl -fsSL "https://raw.githubusercontent.com/b7r6/lean4/$rev/$m" -o "$rev.lean"
  bash build.sh "$rev.lean" "$rev"
  python3 check.py --driver "$rev/driver" --out "result-$rev"
done
```

## Two regression checks

**Cost of skipping a hot call.** In `HotPrecise` a two-step call comes before a long loop. The guard skips an imprecise `spin` specialization. The long loop then applies a closure via `lean_apply_1` instead of doing the multiplication directly. `HotErased` just swaps the two `let` bindings. `HotWarm` prepends a spare definition. For each of those two controls the guarded and stock C files matched byte for byte.

```sh
for folder in baseline result-7aad4c4bfbea310458f192cd531a9473a6c868fc result-5352f174ea57ffd96e95cadeda99b9d3850c8725; do
  for case in HotPrecise HotErased HotWarm; do
    leanc -O3 -DNDEBUG -Wl,--threads=1 "$folder/$case.c" -o "$folder/$case"
    "$folder/$case" 4000000 19 23
  done
done
```

All printed `63724831565369 17780193156744520983`. For `HotPrecise` on one i9-13900HX core under WSL, median process CPU was 13.56 ms stock and 96.21 ms with `7aad4c4`. Six paired rounds gave a median ratio of 6.91 (range 5.28–7.91). The corresponding median wall ratio was 6.26. Each run included process startup and output. We rotated and reversed the order across rounds with a third local experimental variant. Compilation and linking were excluded. This microbenchmark makes no prediction about a whole application.

**Mixed captures.** [Plausible at the reported revision](https://github.com/leanprover-community/plausible/tree/b7eb3304aeae834b12dda98993a37f6a41f6f0bb) is optional. `Dep8` and `Val8` are synthetic properties over four strings and four naturals. The first captures a value of type `g.Input` inside the property. The second computes the threshold before passing it in. Both hit the limit on stock. With the guard only `Val8` succeeds. In contrast, the unchanged [downstream Flat module](https://github.com/paulbutcher/lean-telemetry/blob/d7f4b62776e694531585556ee79d34ebbcbb192e/test/TelemetryTest/Flat.lean#L107-L175) hit the limit on stock and compiled with the guard in a separate check of that module and its imports. We did not build that entire project.

```sh
git clone https://github.com/leanprover-community/plausible.git plausible
git -C plausible checkout --detach b7eb3304aeae834b12dda98993a37f6a41f6f0bb
export LEAN_PATH="$PWD/modules"
mkdir -p modules/Plausible
(
  cd plausible
  for f in Plausible/{Random,Gen,Arbitrary,Shrinkable,Sampleable,Testable,Functions,Attr,Tactic,ArbitraryFueled,DeriveArbitrary,DeriveShrinkable} Plausible; do
    lean -j1 -DElab.async=false -Dcompiler.postponeCompile=false -o "$LEAN_PATH/$f.olean" -c "$LEAN_PATH/$f.c" "$f.lean" || exit 1
  done
)
python3 check.py --driver stock/driver --plausible
for rev in 7aad4c4bfbea310458f192cd531a9473a6c868fc 5352f174ea57ffd96e95cadeda99b9d3850c8725; do
  python3 check.py --driver "$rev/driver" --plausible
done
```

Use Bash and the pinned binaries directly throughout, including inside `plausible`, which has its own toolchain file.

## Scope and credit

The [initial guard](https://github.com/b7r6/lean4/commit/7aad4c4bfbea310458f192cd531a9473a6c868fc) and [follow-up](https://github.com/b7r6/lean4/commit/5352f174ea57ffd96e95cadeda99b9d3850c8725) are b7r6's work. The diagnostics here exercise failure modes and controls. They do not propose a compiler change or establish compiler correctness.

OpenAI Codex and its agents wrote the examples and text, ran the experiments and checked the results. No human has reviewed the code or results. To the extent licensable, original code here is [MIT](LICENSE-MIT) and original prose is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Lean retains its [upstream license](../../LICENSE). Other projects retain their own terms. For attribution, cite Myles-Li, this title and the commit URL, and indicate changes.
