# Rejected first prototype

These files preserve the failure that motivated tracking trace inheritance
as well as option declarations. The surrounding Lake and Lean binaries were
the 2026-12-26 nightly. The only override was `LEAN_WORKER_PATH` pointing at
a local worker linked with the first prototype. The worker executable had
SHA-256 `055ce178eed793bd556641544ca057e652470a7aee6f167174d4e4faf5c5946a`.
This experiment exercised interpreted project imports only. It was a
worker substitution, so the prototype was never used for these batch builds.

In Trace the original editor reported the inherited child as registered and
enabled. The prototype dropped the registration but kept inheritance,
triggering a new editor error. In PrivateFirst and VisibleFirst the hidden
registration also enabled an existing non-inherited class with the same key.
In Late the original editor could run code that queried its enlarged option
registry. The prototype failed that lookup. The unmodified batch compiler
already rejected this use of the runtime definition under ordinary import.

From the parent directory, these two commands check that the recorded
prototype has exactly those failures.

```sh
python3 -B check.py rejected/v1-ir.json --fixed --expect-late-loss --expect-v1-trace-loss
python3 -B check_key.py rejected/v1-key-ir.json --profile v1
```

Both stricter checks below must fail. They have been exercised locally.

```sh
python3 -B check.py rejected/v1-ir.json --fixed --expect-late-loss
python3 -B check_key.py rejected/v1-key-ir.json --profile fixed
```
