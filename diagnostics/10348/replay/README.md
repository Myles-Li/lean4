# Replay both directions of Lean 4 [#10348](https://github.com/leanprover/lean4/issues/10348)

Changing the second header can remove or add an error on the unchanged first header.

```lean
module
abbrev LocalT := Nat
mutual
  def f : LocalT := 0
  def g : Nat := 1
end
#check Nat
```

1. Insert `public ` before the second `def`. A fresh check reports an unknown `LocalT` on the first header. Affected sessions keep just the information message `Nat : Type`.
2. Start a new session **with** that insertion already present, then delete it. A fresh check accepts the new text. Affected sessions retain the first-header error.
3. In either direction change the first value from `0` to `3`. The discrepancy persists. Rename `f` to `z` and the diagnostics agree again.

The two directions need distinct starting sessions. Undoing a change in one session can hide both discrepancies.

## Run

Use Python 3.10 or newer and the absolute path to the actual Lean binary, outside an active Lake environment and without a custom search path or worker override. The recorded runs used Linux x86_64. Start in the directory containing the two Python files.

```sh
python3 -B replay.py --lean "$LEAN" --out before
# Expect exit 1 on an affected binary.
python3 -B verify.py --expect affected before
python3 -B replay.py --lean "$PATCHED_LEAN" --out after
python3 -B verify.py --expect fixed --baseline before after
```

Use a new output directory per run. The driver prints observed/fresh error counts for each version. An asterisk marks a difference in the full LSP diagnostic multiset, including message, severity, ranges and other fields. Exit 0 requires agreement, exit 1 with a completed `summary.json` means a discrepancy, and exit 2 can indicate a failed reference check. A traceback or missing summary invalidates a run.

The optional `--issue FILE` switch adds [hargoniX's original example](https://github.com/leanprover/lean4/issues/10348). Supply the first Lean snippet from the issue without fences to **both** scripts. The normalized SHA-256 digests of the first and last texts are checked. The issue snippet and transcripts containing it should remain separate from material licensed as original work.

## How it works

* Each distinct text goes through `lean -j1 --json Test.lean` and a new `lean --server` session. The test checks the CLI exit status and compares visible diagnostics by severity, message, start and full end position. All input is ASCII. CLI lines start at one. An absent CLI end position counts as the start.
* Each edit history starts another server and opens the initial text once. The file on disk stays at its initial state while the client sends one edit at a time to the same URI. On Linux the scripts check the worker PID and process start ticks under `/proc` after every wait, with a distinct worker per session. This process check says nothing about how much work was reused.
* After each open or change, wait for a successful [`textDocument/waitForDiagnostics` reply](https://github.com/leanprover/lean4/blob/10a199ed5bdc1a997d2c8f9775cda8db49d1159e/src/Lean/Data/Lsp/Extra.lean#L34-L51). Select the last complete publication for that URI and version **before** the reply. A missing publication or an incremental append aborts the test. Shutdown may clear diagnostics. The client does not advertise inlay-hint refresh support and may answer an unsolicited refresh with JSON-RPC error `-32601`.
* `raw.json` preserves source texts, CLI data, parsed JSON-RPC messages, worker identities and selected publications. `summary.json` lists the comparisons. The offline verifier reconstructs the edits and checks the selections and summary. It shares the input plan and CLI comparator with the driver. Its affected profile permits only the exact identified header errors to disappear or persist. Its fixed profile requires agreement throughout. With `--baseline` it also checks for changes to CLI results and full fresh diagnostics.
* The verifier corrupts temporary copies in memory to check rejection of a wrong URI, wrong version, append notification, missing publication, failed wait and wrong edit.

## Coverage

| History | Edit | Affected result |
| --- | --- | --- |
| `range-add`, `range-remove` | Exact insertion/deletion at zero-based (4, 2), then body and name edits | The stale result survives the body edit only |
| `full-add`, `full-remove` | Full-document replacement | Same two discrepancies |
| `keys-add`, `keys-remove` | Seven individual insertions or backspaces | Same final discrepancies. Backspacing also retains the stale error at all six incomplete prefixes |
| `exposed-*` | Make the alias public from the outset | Both directions agree |
| `body-only-*` | Use the alias only in the first body | Both directions agree |
| `first-*` | Toggle visibility on the first declaration itself | Both directions agree |
| `type-error` | Set the second value to `false`, then back to `1` | Type error appears and clears |
| `issue-two-step` | Insert `mutual`, then `end` | Two extra errors after the second edit |
| `issue-direct` | Introduce the block in one replacement | Agrees |
| `issue-delete-end` | Delete `end`, then put it back | The incomplete state lacks two errors while retaining the syntax error |

The default suite covers 18 distinct texts and 13 histories with 43 versions, including the initial opens. Adding the issue fixture brings the totals to 21 texts, 16 histories and 51 versions. The results describe specific edit paths. They do not estimate prevalence or establish anything about kernel acceptance.

The scripts and this description were prepared by Codex. No human review is claimed. Credit for the original issue example goes to hargoniX.
