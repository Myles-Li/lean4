# Post hoc check of two extra second-pass rewrites

The [earlier experiment](../../fix/direct-10a199ed.json) compared placements
of two list rewrites on targeted examples. Here we test its `late` variant
against the three sets of already observed equations on the unmodified
stage1 build of [10a199ed](https://github.com/leanprover/lean4/commit/10a199ed5bdc1a997d2c8f9775cda8db49d1159e).
This is a regression check after development. No batch is fresh for this
variant. The [original comparisons](../README.md) stand separately.

| Batch | Original direct tactic | Second-pass variant | Gained | Lost | False claims rejected |
|---|---:|---:|---:|---:|---:|
| Development | 72/72 | 72/72 | 0 | 0 | 4/4 |
| Earlier held | 80/80 | 80/80 | 0 | 0 | 4/4 |
| Additional contexts | 36/36 | 36/36 | 0 | 0 | 4/4 |

The [runner](check.py) starts with [DirectSlices.lean](../../../compat/DirectSlices.lean).
It changes the ordinary pass following `<;>` to
`simp [↓ List.length_take, List.dropLast_eq_take]`. The fallback remains
unchanged. The generated module has SHA-256
`b8b48ee6b64c7d99ca0dbe9b425be19a1555cfd9d65029f4a4ee3b913ff71aec`,
identical to the `late` entry in the earlier experiment. It compiles in a
temporary directory using the original module and tactic names.

The [report](report.json) records each batch's input digest, exit status,
full failed declarations and diagnostics, then the digest, exit status and
axiom counts of its clean successful replay. For each batch, the attempt
and replay input hashes both matched their original direct-tactic records.
Each initial run exited 1 with exactly the four deliberately false cases
still open. Each replay exited 0. Every replayed named proof used only
axioms from `propext`, `Classical.choice` and `Quot.sound`. We reused the
existing independent validity records for the same statements. This
experiment omits one-sided type probes. It gives no estimate of costs,
termination or behavior on new inputs.

## Reproduce

Run here with Python 3.10 or newer. Set `STOCK` to the absolute path of
the unmodified Lean binary. The first command verifies inputs without
running Lean. The second compiles the temporary variant and checks all
three batches serially. Use a fresh output path.

```sh
python3 -B check.py
python3 -B check.py --lean "$STOCK" --out replay.json
```
