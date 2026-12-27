# A regression for the upstream package harness

Use a configured and built Lean checkout at the pinned revision. From the review directory, set `TREE` to the checkout's absolute path and run with a new output directory.

```sh
bash upstream/run.sh "$TREE" output-option-phase
```

The [wrapper](run.sh) copies only the [test package](tests/pkg/option_phase/run_test.sh) to a fresh directory. The generated stage1 harness supplies the Lean installation, comparison functions and a scratch directory. The fixture is also laid out for placement in `tests/pkg/option_phase` before CMake test discovery. It is separate from the existing CTest sample. Run it once before patching the tree and again after rebuilding.

The [source](tests/pkg/option_phase/OptionPhase/Source.lean) defines one meta and one runtime option. A runtime initializer reads the runtime option before returning 37. The [bridge](tests/pkg/option_phase/OptionPhase/Bridge.lean) exports a function that reads that initialized value. Four files use [Lean's server test runner](tests/pkg/option_phase/Runner.lean) and compare complete diagnostic publications, including positions.

| Consumer | Batch check by this test | Expected server result |
| --- | --- | --- |
| [Hidden](tests/pkg/option_phase/Hidden.lean) | Reject hidden meta key | Same unknown-option error |
| [Direct](tests/pkg/option_phase/Direct.lean) | Reject runtime key only | Same error on the second setting |
| [Meta](tests/pkg/option_phase/Meta.lean) | Both options accepted and evaluation prints 37 | 37 |
| [Evaluate](tests/pkg/option_phase/Evaluate.lean) | Intentionally omitted | 37 from an editor-only runtime dependency |

The baseline must fail on the two missing errors, after the positive controls pass. Both diffs are collected before failing. On the candidate all four publications must match. Expected files came from an exploratory worker and were checked against the intended errors, ranges and values before running the two stage1 variants. The separate main experiment compares real `lake build` targets with fresh `lake serve` sessions.
