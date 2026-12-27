# leanprover/lean4#12732. Compare batch behavior with the server on the same files.
lake build OptionPhase.Bridge
capture_fail lake env lean Hidden.lean
check_out_contains 'Unknown option `phaseVisible`'
capture_fail lake env lean Direct.lean
check_out_contains 'Unknown option `phaseRuntime`'
capture lake env lean Meta.lean
check_out_contains '37'
# The runtime-only #eval in Evaluate is deliberately specific to the editor.
failed=0
for f in Meta Evaluate Hidden Direct; do
  capture_only "$f.lean" lake env lean --run Runner.lean -p "$f.lean"
  check_exit_is_success
  (check_out_file) || failed=1
done
if ((failed)); then fail "Unexpected option diagnostics"; fi
