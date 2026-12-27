import Lean

open Lean Elab Tactic

-- Read the same custom info used by the TryThis code action provider.
private partial def edits : InfoTree → List Lsp.TextEdit
  | .context _ t => edits t
  | .hole _ => []
  | .node i cs => Id.run do
    let rest := cs.toList.flatMap edits
    let .ofCustomInfo { value, .. } := i | return rest
    let some info := value.get? Lean.Meta.Tactic.TryThis.TryThisInfo | return rest
    return info.edit :: rest

-- Check a single edit and reparse it in the saved, unmodified proof state.
elab "replay_edit " expected:str " from " t:tactic : tactic => withEnableInfoTree true do
  let saved ← saveState
  let n := (← getInfoTrees).size
  evalTactic t
  let found := ((← getInfoTrees).toList.drop n).flatMap edits
  let [edit] := found | throwError "expected one code action, got {found.length}"
  let some range := t.raw.getRange? | throwError "missing tactic range"
  unless edit.range == (← getFileMap).utf8RangeToLspRange range &&
      edit.leanExtSnippet?.isNone && edit.newText == expected.getString do
    throwError "unexpected edit: {(toJson edit).compress}"
  saved.restore (restoreInfo := true)
  logInfo m!"verified edit: {(toJson edit).compress}"
  let .ok replacement := Parser.runParserCategory (← getEnv) `tactic edit.newText
    | throwError "could not parse replacement"
  Term.withoutErrToSorry <| withoutRecover <| evalTactic replacement

-- The first goal happens to agree with the rewritten hypothesis.
example (P Q : Prop) (e : P = Q) (h : P) : Q := by
  replay_edit "rw [e] at h" from rw? at h
  exact h

-- The rewrite lemma is shadowed, so the edit must expose it.
example (P Q : Prop) (_e : P = Q) (_e : Nat) (h : P) : Q := by
  replay_edit "(expose_names; rw [_e_1] at h)" from rw? at h
  exact h

-- Changing only the first example's goal should not remove the edit.
example (P Q : Prop) (e : P = Q) (h : P) : Q ∨ False := by
  replay_edit "rw [e] at h" from rw? at h
  exact .inl h
