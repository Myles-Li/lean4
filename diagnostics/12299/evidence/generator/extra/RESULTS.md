# Additional contexts on the stock build

The [extra batch](README.md) was fixed before running the new
[DirectSlices tactic](../../../compat/DirectSlices.lean) on it. The tactic
was designed after the earlier development and held batches had been
observed. Its SHA-256 at the time of testing was
`777794e11ae3041bfdad0f74a9a26249f6be25bab5759655aac5a672d52fb836`.

| Configuration | Closed / 36 | Gained from stock | Lost from stock | False claims rejected / 4 |
|---|---:|---:|---:|---:|
| [Stock simp](stock.json) | 4 | — | — | 4 |
| [Staged tactic](staged.json) | 34 | 30 | 0 | 4 |
| [DirectSlices tactic](direct.json) | 36 | 32 | 0 | 4 |
| [Late suffix rule](suffix.json) | 10 | 6 | 0 | 4 |
| [Narrow rules plus ByteArray proof migration](narrow.json) | 32 | 28 | 0 | 4 |

The two additional cases closed by `simp_via_list` over the staged tactic
place an extract after dropping or taking a prefix. One compares reversed
lists (`extra_21`). The other compares applications of an arbitrary
predicate (`extra_23`). See the [case table](../direct-matrix.tsv).
The six extra stock successes with the late suffix patch were
`extra_01`, `04`, `06`, `13`, `25` and `26`.
The built narrow change includes the separate
[ByteArray proof migration](../../../compat/bytearray.patch). It leaves
`extra_21`, `23`, `29` and `30` open. The last two wrap round trips in an
option or product. The extra batch is a follow-up to the original library
comparison.

The four negative controls change a reversal, an index, the head of an
extracted slice and the length of a result appended to an empty slice.
The reports retain every Lean diagnostic. Importing and opening DirectSlices
left ordinary simp outcomes and diagnostics unchanged for all 40 cases.
The ordinary-simp check was performed for DirectSlices in this extra batch.
The staged tactic's separate import-only comparison covered the two earlier
batches.

## Correction before scoring

The original validity file failed on `extra_36`. Its proof stopped at
`[].head? = none`. The attempt phase had not started. The
[original diagnostics](validity-original.json) were reproduced with the
frozen source, whose SHA-256 is recorded in [freeze.json](freeze.json).
The [corrected proof driver](verified.py) adds only `List.head?_nil` to that
rewrite list. It preserves every claim, including the original false claims
and their checked negations. The corrected proof SHA-256 is
`be43f415ceeb7221c9224ba339c8f94eb4eba3c6f437bdb356a1b0a23073f52a`.
The ordinary attempt input still hashes to
`874ef3a2665cf3ce4b8147a6d9b11e96ceb76490e7963a47fee142bed60e97cb`.
No case was dropped. All 40 corrected validity checks passed. The independent
success-only replays passed using at most `propext`, `Classical.choice` and
`Quot.sound`.

## Replay from this directory

Use absolute executable paths. The fresh output names below preserve the
recorded files. The direct driver verifies the stock proof record.

```sh
python3 -B family.py
python3 -B measure.py --emit validity | sha256sum
python3 -B verified.py --emit | sha256sum
python3 -B verified.py --lean "$STOCK" --out stock-replay.json
python3 -B verified.py --lean "$STOCK" --module ../../fix/staged/ArraySlice.lean --out staged-replay.json
python3 -B ../direct.py extra --lean "$STOCK" --base stock-replay.json \
  --module ../../../compat/DirectSlices.lean --out direct-replay.json
python3 -B verified.py --lean "$SUFFIX" --out suffix-replay.json
python3 -B verified.py --lean "$NARROW" --out narrow-replay.json
python3 -B measure.py --compare stock-replay.json staged-replay.json
python3 -B measure.py --compare stock-replay.json suffix-replay.json
python3 -B measure.py --compare stock-replay.json narrow-replay.json
```

The original `measure.py --lean` command intentionally still encounters the
frozen proof gap. Use `verified.py` for the scored version. The code in this
directory retains the original proof and the exact correction separately.
