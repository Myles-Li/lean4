# Auditing the December Batteries runs

The array modules built in all seven runs. The original scoped client passed in five runs and failed twice with candidate B. Both failures left exactly the same goal at line 13. The separate one-line repair passed in all four runs on the nightly-tracking Batteries checkout. The library and client outcomes are counted separately.

## Unpatched controls

Both [Batteries source trees](december.md) build the two target array modules with the unmodified Lean source build. The checkout that tracks the December nightly also builds its library and test modules cleanly apart from one deprecation warning. The main checkout already fails elsewhere when forced onto the newer Lean.

| Batteries | Tool | Array modules | Library | Test modules | Client |
| --- | --- | --- | --- | --- | --- |
| `3424b3f2` | stock | [2/2](../main/current-stock/scan.log) | [203/208, failed](../main/current-stock/library.log) | no run | [pass](../main/current-stock/client.log) |
| `eeea0b81` | stock | [2/2](../main/bump-stock/scan.log) | [208/208 and root](../main/bump-stock/library.log) | [90/90](../main/bump-stock/tests.log) | [pass](../main/bump-stock/client.log) |
| `eeea0b81` | pinned nightly | [2/2](../main/bump-latest/scan.log) | [208/208 and root](../main/bump-latest/library.log) | [90/90](../main/bump-latest/tests.log) | [pass](../main/bump-latest/client.log) |

Library coverage counts distinct `Built` markers in the combined scan and library logs, checked against the 208 Lean files under `Batteries/`. The top-level `Batteries.lean` import is separate. Test coverage counts the 90 Lean files under `BatteriesTest/`, including `array_scan`. Both successful test builds warn at `BatteriesTest/rfl.lean:16` about the deprecated name `Setoid.iseqv`. Lake's final totals of 28, 421 and 602 are job counts with dependencies. The tests command builds the test modules. No separate test executable or package linter is implied.

In the failing library run, `Bool` produces six errors about renamed fields of `WellFoundedRelation`. Four declarations in `Float.Bits` are already present. The other three missing module markers belong to `Float`, `Float.Elementary` and `Float.Scale`. These modules and the root import provide no passing coverage. The run also reports 18 deprecations. The runner skips test modules for this checkout. The [client](../../compat/BatteriesClient.lean) imports the working array modules and the [scoped proof aid](../fix/staged/ArraySlice.lean). It uses the explicit Batteries declaration, checks two composed equalities and inspects the simplified hypothesis in a fourth example.

## Patched runs

The same source checkout produced the same Lake module statuses and diagnostics as its unmodified control in each comparison. The three `current` library runs share the Bool and Float failures. On `bump`, all four library and test builds completed with the same single test warning. The two candidate builds test [A, the post-order suffix rule](../../compat/suffix.patch), and [B, the pre-order rules](../fix/array-slices.patch). **Every B run here uses the additional [ByteArray proof change](../../compat/bytearray.patch).** The initial B build stopped in `ByteArray.append_eq_fastAppend`. The [recovery receipt](../main/narrow/narrow-recover.log) identifies the two source files used in the rebuilt snapshot.

| Batteries | Tool | Array modules | Library | Test modules | Original client |
| --- | --- | --- | --- | --- | --- |
| `3424b3f2` | A | [2/2](../main/current-suffix/scan.log) | [203/208, failed](../main/current-suffix/library.log) | no run | [pass](../main/current-suffix/client.log) |
| `eeea0b81` | A | [2/2](../main/bump-suffix/scan.log) | [208/208 and root](../main/bump-suffix/library.log) | [90/90](../main/bump-suffix/tests.log) | [pass](../main/bump-suffix/client.log) |
| `3424b3f2` | B | [2/2](../main/current-narrow/scan.log) | [203/208, failed](../main/current-narrow/library.log) | no run | [line 13 failed](../main/current-narrow/client.log) |
| `eeea0b81` | B | [2/2](../main/bump-narrow/scan.log) | [208/208 and root](../main/bump-narrow/library.log) | [90/90](../main/bump-narrow/tests.log) | [line 13 failed](../main/bump-narrow/client.log) |

Both original B clients fail while proving that a drop followed by a take agrees with a single extract. They leave this arithmetic obligation.

```lean
min j (xs.size - i) = min (min (i + j) xs.size - i) (xs.size - i)
```

This is a failure of the local helper used with B. The underlying Batteries array proofs had already compiled successfully. The [separate replay](../../build/fused.sh) replaces only the tactic on line 13 with `simp only [Array.take_eq_extract, Array.drop_eq_extract, Array.extract_extract, Nat.add_zero]`. The original script and diagnostics remain intact. This replay passed on [the pinned nightly](../main/bump-latest/fused.log), [stock](../main/bump-stock/fused.log), [A](../main/bump-suffix/fused.log) and [B](../main/bump-narrow/fused.log), all using the same `eeea0b81` checkout. No repaired-client result is claimed for `3424b3f2`.

## What the offline check can establish

The [checker](audit_batteries.py) reads the archived files. It verifies source hashes, archive IDs, pins, Lake exit codes, module inventories, warnings, errors, client output and completion markers. The reference digest for each Lake log sorts the lines and removes per-job progress counters and elapsed times from Lake status lines. All diagnostic text and the final job totals remain. This ignores scheduling order and checks consistency with the controls. A changed diagnostic triggers review even when the command still exits successfully.

The separate [client runner](../../build/client.sh) stops on failure. Its client exit code is absent from the Lake `status.txt`. For the five successful clients, the checker compares every line in order, including the two source hashes printed after Lean exits. For the two `narrow` clients it requires the precise diagnostic, context and goal at `BatteriesClient.lean:13:54` followed by the three expected query outputs. The failure interrupts the runner before it prints the hashes. The checker independently verifies both source files shipped here. It reconstructs the one-line edit in memory and compares the expected line, queries and three hashes with each of the four `fused.log` files. These checks keep the original client outcomes intact.

The three control fingerprints in `tool.txt` were collected with [identify.sh](../../build/identify.sh) from the retained tool snapshots **after** the control builds. The original `version.txt` files record the tools' own versions and the hashes of the Batteries sources. The check compares Lean source, launcher and public and private object hashes with the separate CTest build receipt for each local compiler. For the released nightly it checks the fixed version and hashes. The unmodified source build and the released nightly have matching target source and object files. Their Lean and Lake launchers have different hashes. Since the fingerprints were collected separately, they support consistency checks and cannot prove which files a past process opened.

Run the checks from this directory using Python 3.9 or later. The optional archive check reads both local Batteries tarballs and verifies the two sets of module names. The checker also rejects recognizable absolute paths and local identifiers in the cell files. See the [three-control receipt](batteries-controls.log) and [complete comparison](batteries.log).

```sh
python3 -B audit_batteries.py --controls
python3 -B audit_batteries.py
python3 -B audit_batteries.py --archives "$ARCHIVES"
```

Omit `--controls` to require all seven cells, including both source checkouts paired with each of the two experimental Lean builds. Use `--logs PATH` to select a different copy of the evidence tree. The directory must contain the cell directories and the corresponding `stock`, `suffix` and `narrow` build receipts, as applicable. The checker is specific to the archived experiment. It does not run a build or fetch sources.
