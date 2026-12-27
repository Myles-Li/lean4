# Option lookup, completion and hover in Lean 4

The fixtures extend [thorimur’s report](https://github.com/leanprover/lean4/issues/12732). The report already identifies the fallback hover. These probes distinguish the option key, the declaration used for documentation and the registration available to a given build. They also check completion edits and alternative routes for setting or referring to an option.

## Reproduce the pair

Run `python3 -B compare.py` in this directory to check the ten recorded stock and candidate reports offline. It checks the remaining discrepancies explicitly. A successful exit means the results match the stated expectations, including the counterexamples below.

For a live replay, use Python 3.10 or newer on Linux. Set `STOCK` and `CANDIDATE` to the installation prefixes from the [build guide](../Reproduce.md) and `OUT` to a new output directory. Each prefix must contain matching `bin/lean` and `bin/lake` executables. The probes use [the shared transport](../server/lsp.py) and read Linux worker metadata from `/proc`. They create temporary packages, use two Lean threads, set the toolchain prefix, clear inherited Lean overrides and refuse to overwrite reports. Each option probe here launches `lean --server` directly. The main replay also tests the Lake server launcher.

~~~bash
set -eu
mkdir "$OUT"
for tag in base patched; do
  if [ "$tag" = base ]; then
    BIN="$STOCK/bin"
    UI=baseline
    ENTRIES=baseline
  else
    BIN="$CANDIDATE/bin"
    UI=parity
    ENTRIES=split
  fi
  for mode in ir native; do
    python3 -B probe.py --bin "$BIN" --mode "$mode" --expect "$UI" --out "$OUT/$tag-$mode.json"
  done
  python3 -B check_reports.py "$OUT/$tag-ir.json" "$OUT/$tag-native.json" --self-test
  python3 -B entrypoints.py --bin "$BIN" --out "$OUT/$tag-entrypoints.json"
  python3 -B check_entries.py "$OUT/$tag-entrypoints.json" --expect "$ENTRIES"
  python3 -B boundaries.py --bin "$BIN" --out "$OUT/$tag-boundaries.json"
  python3 -B trace_dependency.py --bin "$BIN" --expect leak --out "$OUT/$tag-trace.json"
done
python3 -B compare.py --directory "$OUT"
~~~

`baseline` tests the expected behavior of unmodified Lean. `parity` requires agreement at the tested surfaces. For `check_entries.py` the `split` profile requires agreement at the front end while raw IO retains the server view. `boundaries.py` reports observations that `compare.py` verifies. Compare both messages and exit codes.

## Interpreting the UI probe

[The fixture](probe.py) builds its provider, a private bridge and a public bridge. Each consumer has nine `set_option` lines under test, two deliberately unknown prefixes for completion and six `#check` lines. A second setting for one key has a value of the wrong type. Every consumer therefore fails as a whole. “Accepted” here means no error on the specified line. The real `lake build` and one fresh `lean --server` session see the same source bytes for each consumer. The transport checks final diagnostics for the file and version after `textDocument/waitForDiagnostics`. A successful final `#check Nat` in the worker is required.

* There are 45 settings and 45 hover requests per mode. A recognized option with a bad value still has option-specific help. Unknown options may yield generic command help. The JSON replaces that long boilerplate with a marker.
* There are ten completion requests per mode, one at the end of each of the prefixes `z12732` and `pp.univer` in each file. We score the eight selected keys once per file, giving 40 label checks. A matching label must also include the expected description and replacement text. The saved subset omits unrelated labels. The offline check verifies the two replacement ranges, item kind and current value.
* The checker regenerates input digests, cross-checks error lines against observations, and requires independently specified build, declaration and UI expectations. Its self-test corrupts a copy of each report in eleven ways. The selected examples give no prevalence estimate.

### Matched stage1 builds at 10a199ed

On x86-64 Linux, the [stock interpreted](base-ir.json) and [stock native](base-native.json) observations agreed with a separate pilot on nightly 7ce91483. The [candidate interpreted](patched-ir.json) and [candidate native](patched-native.json) checks used the same generated Lean files. All five candidate reports in this directory were regenerated after the native symbol probe’s return type was corrected to match the generated C declaration. Each row covers five consumers. Project libraries were absent from the interpreted workers. The native workers with a project import mapped the provider library.

| Build and project configuration | Setting decisions or error kinds differing from Lake | Hover mismatches | Completion label mismatches | Known labels retained |
| --- | ---: | ---: | ---: | ---: |
| Stock, `precompileModules = false` | 8/45 | 8/45 | 7/40 | 18/18 |
| Candidate, `precompileModules = false` | 0/45 | 0/45 | 0/40 | 18/18 |
| Stock, `precompileModules = true` | 0/45 | 0/45 | 0/40 | 25/25 |
| Candidate, `precompileModules = true` | 0/45 | 0/45 | 0/40 | 25/25 |

In stock interpreted mode, five keys leaked through the private bridge. Giving `z12732Meta` a numeral produced a type mismatch in the editor and an unknown option in Lake. A regular `public register_option` without `meta` also leaked through direct and public imports even though its declaration passed `#check` in both tools. In the transitive `meta import` case the tools accepted all five settings, including the trace class and a direct `Lean.registerOption` without a matching declaration. The namespaced registration uses `z12732Key` for settings and `Inner12732.z12732Key` for its declaration. The latter works as a name under direct import but is an unknown option.

The pair checker compares Lake error headers, all `#check` outcomes, the contents of retained completion items and the status and hover of every setting whose key Lake recognizes. Those 21 interpreted and 29 native observations, which include wrong-value cases, were unchanged. The five-key example, completion requests and extra probes are separate from the main project case count.

## Built-in lookups to audit

The following is a source audit at [10a199ed](https://github.com/leanprover/lean4/tree/10a199ed5bdc1a997d2c8f9775cda8db49d1159e). Search `src` for `getOptionDecl`, `getOptionDecls`, `getOptionDefaultValue`, `getOptionDescr`, `elabSetOption` and `evalSetOptions`. If the full IO registry remains available to runtime code, these built-in clients should use the same view as the batch elaborator for the current file.

| Path | Reason |
| --- | --- |
| [SetOption](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/SetOption.lean#L58-L70) | Command, term, tactic, grind and linter clients call the same elaborator. It records a completion site before looking up a key and pushes option info before checking its value. |
| [Completion](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Server/Completion/CompletionCollectors.lean#L538-L563) and [hover](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/InfoTree/Util.lean#L320-L325) | Completion independently enumerates the registry. Hover uses the declaration’s docstring and falls back to the option description. When no option info is emitted there may still be generic command help. |
| [Header reparse](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Language/Lean.lean#L328-L352) | After imports, `reparseOptions` removes `weak`, ignores unknown weak keys, rejects unknown strong keys and parses values left as strings. In contrast, the initial parsers in `src/Lean/Shell.lean` and `src/LeanIR.lean` run before these imports. |
| [Configuration](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/ConfigEval/Extra.lean#L21-L36) | [Simp and dsimp](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/Tactic/Simp.lean#L52-L100) add the `tactic.simp.user` prefix to `user.*`. The allowed value types differ from `set_option`. The lookup should nevertheless agree. |
| [Verso docs](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/DocString/Builtin.lean#L1156-L1233) | Check the option role with both a name and a full setting, the doc command at line 1336 and the raw-name suggestion at line 1512. The suggestion for a syntactically valid setting uses parsing alone. |
| [`#where`](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Elab/BuiltinCommand.lean#L729-L752) | Its formatter enumerates settings already in scope and compares them with registered defaults. An unknown key gets a commented-out setting marked unknown. |

The [entrypoint probe](entrypoints.py) uses `precompileModules = false` and imports Lean in all consumers to isolate registration from notation availability. On [stock stage1](base-entrypoints.json) the ordinary indirect case reports five unknown options in Lake and none in the editor, for `simp`, `dsimp`, two Verso roles and a Verso command. The meta and direct controls succeed in both. The absent-provider control has five unknown options in each.

Lake supplies `leanOptions.weak.tactic.simp.user.z12732 = "true"`. A `run_cmd` checks whether the option survived. On stock Lean this happens in the editor alone for the ordinary indirect case. Separate `lake env lean` calls with `-Dweak.` and `-D` respectively drop the unknown setting and reject it at the header. After probing that distinction the fixture deliberately inserts an option into the scope to exercise `#where` even in a build that dropped the setting. The checker compares only the line for this key because the tools have different internal options. The two raw probes read `Lean.getOptionDecls` via `run_cmd` and `#eval`. The [candidate](patched-entrypoints.json) brings the weak setting, `#where` classification and five diagnostics into agreement. The two raw probes still see the indirect registration in the server alone. Arbitrary third-party elaborators may use these same IO calls.

## Separate limits

The [boundary probe](boundaries.py) keeps two additional cases out of the counts. On [both the stock](base-boundaries.json) and [candidate](patched-boundaries.json) compilers, an interpreted build importing a named `private meta register_option` fails with an unknown private declaration on the header. Its server gets to `#check Nat`. A second file tests an inherited trace class behind a private bridge. With only its parent enabled, the underlying trace check returns false in the interpreted build and true in the editor. [Trace registration](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Util/Trace.lean#L384-L393) also writes a separate set. Restoring only the option map can leave that side effect visible. The candidate rejects the hidden child as a setting in both tools while preserving the raw inheritance difference. Both native controls build successfully and reach the final check.

The [dependent registration probe](trace_dependency.py) shows how a third-party initializer can feed that separate state back into option registration. A visible initializer directly reads `Lean.inheritedTraceOptions.get`, computes the status of a hidden trace child with its parent enabled, and calls `Lean.registerOption` for exactly one of two keys. It never queries `Lean.getOptionDecls`. The [stock](base-trace.json) and [candidate](patched-trace.json) interpreted builds each accept only `z12732Off` under ordinary import. Each corresponding editor accepts only `z12732On`. The meta and native controls accept only `z12732On` in both tools. Each file deliberately tries both keys, so both exit statuses alone would miss the discrepancy. Use `--expect leak` for this exact pattern and `--expect isolated` to require agreement. The experiment tests direct access to another mutable global variable, separate from the built-in configuration routes above.
