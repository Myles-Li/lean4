# Removing an unrelated definition changes what Lean prints for `f`

Open the following file and let the Lean language server finish. Delete the entire line declaring `k` in one edit, wait for diagnostics, then restart the file worker without editing again.

```lean
mutual
  def f : Nat := g
  def g : Nat := 1
  def h : Nat := 2
  def k : Nat := 3
end
#print f
#reduce f
#check Nat
```

On Linux x86-64 Lean [nightly 2026-12-27](https://github.com/leanprover/lean4/commit/c2d55cda014646dd97e790743207ee6cdfb0f106) and [nightly 2026-12-26](https://github.com/leanprover/lean4/commit/7ce91483473c10498e939add51e96b26f0008bbb), the unmodified server gives the following results.

| Observation | Initially | After deletion | Fresh on shorter text |
|---|---|---|---|
| Body displayed by `#print f` | `g` | **`h`** | `g` |
| `#reduce f` | `1` | **`2`** | `1` |
| Errors in the file above | 0 | 0 | 0 |
| Separate run adding `example : f = 1 := rfl` before `#check Nat` from the start | none | type mismatch | none |
| Separate run adding `example : f = 2 := rfl` there from the start | type mismatch | none | type mismatch |

In the two extra runs the diagnostic follows the definition printed by the worker. Fresh batch checks retain `g` and `1` throughout. This demonstrates an incremental elaboration discrepancy. It gives no evidence of a kernel contradiction.

The edit resembles Vtec234's [#8223](https://github.com/leanprover/lean4/issues/8223) and b-mehta's [#9858](https://github.com/leanprover/lean4/issues/9858), which report unknown free variables on removal. Here a reference resolves to another surviving declaration and there is no error in the primary example. No visibility change, module header or recursion is required. Changing `h` to return `8` while deleting `k` makes the incremental result **8**. Changing the syntax of the first body from `(g)` to a space-padded `g` of the same width during deletion restores **1**.

## Replay

From the directory containing `boundaries/` and `replay/`, use Python 3.10+ and a direct Lean binary. On Linux, the client checks the worker via `/proc`. Choose an unused output filename for each run.

```sh
python3 boundaries/boundaries.py --lean "$LEAN" --tail \
  --case clean --case valid --case invalid --out three-cases.json
```

The command checks both directions in separate server processes. On the affected builds three of six incremental lists disagree with fresh diagnostics. The three reverse edits start from a fresh shorter file. For a fix, omit the `--case` arguments and add `--check` to require agreement on all sixteen directions. The client also checks batch output and the exact fresh values.

This example and reproduction were generated with Codex during an investigation of [#10348](https://github.com/leanprover/lean4/issues/10348). No human review is claimed.
