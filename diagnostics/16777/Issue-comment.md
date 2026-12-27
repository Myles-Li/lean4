The scope mismatch jsmorph identified also lets `lake shake --fix B.Target` remove a **required** import without `--force`. When the default library `A` is current and `B.Target` is stale, the edit succeeds and the edited source fails to compile.

Reproduced on Linux x86-64 with stock Lean 4.39.0-nightly-2026-12-27 (`c2d55cda0146`). With that toolchain on `PATH`, run this in a POSIX shell. All edits stay in a fresh temporary directory.

```sh
(
set -eu
tmp=$(mktemp -d) || exit 1
CDPATH= cd "$tmp" || exit 1
cat >lakefile.toml <<'EOF'
name = "slice"
defaultTargets = ["A"]
[[lean_lib]]
name = "A"
[[lean_lib]]
name = "B"
EOF
mkdir B
printf '%s\n' module 'public def mainA : Nat := 2' > A.lean
printf '%s\n' module 'public def leaf : Nat := 7' > B/Leaf.lean
printf '%s\n' module 'import B.Leaf' 'public def valB : Nat := 1' > B/Target.lean
lake build A +B.Target

sed 's/:= 1/:= leaf/' B/Target.lean > saved
cp saved B/Target.lean
lake env lean B/Target.lean
lake build --no-build
lake build --no-build +B.Target || echo "selected check exited $?"
lake shake B.Target || echo "preview exited $?"
lake shake --fix B.Target
cat B/Target.lean
lake env lean B/Target.lean || echo "compiler exited $?"

cp saved B/Target.lean
lake build +B.Target
lake shake --explain B.Target
)
```

The default check passes. The explicit check detects stale `B.Target` (exit 3). Shake should stop there. It suggests removing `import B.Leaf` (exit 1), and `--fix` applies the edit (exit 0). Lean then reports an unknown identifier at `leaf`. Restoring the same source and rebuilding makes `--explain` report that `valB` refers to `leaf`. There is no `open` statement here, unlike #12832.

One caveat for a local experimental fix is that resolving explicit names through `findTargetModule?` can reject modules available only on the search path.

Codex generated and ran this example and drafted this comment. No human review has been recorded.
