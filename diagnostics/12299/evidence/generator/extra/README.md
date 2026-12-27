# Additional contexts

These 40 hand-written cases were chosen after the first held run. They are
a separate challenge for subsequent changes. They do not extend the earlier
denominators. The [generator](family.py) supplies explicit proof plans and
the [freeze record](freeze.json) identifies the Lean inputs.

| Family | True equations | Construction |
|---|---:|---|
| predicate | 6 | Compare applications of an arbitrary predicate on lists |
| lists | 6 | Form an array from a list producer and convert a slice back |
| reverse | 6 | Put the list expression on the left |
| extract | 6 | Mix explicit endpoints with a prefix or suffix in another context |
| consumers | 6 | Use reverse, optional head, cons, map, option and product |
| empty | 6 | Consume a prefix and then drop that whole prefix |

Four separate false equations change an order, count, endpoint or empty
result. Require rejection of each one. Report closed true equations out
of 36, plus gains and losses per declaration against the unmodified build.
Only the tactic script and required imports may change in a tactic trial.
Keep failed declarations out of a separate successful replay. Preserve
diagnostics, exit statuses and input hashes, and report invalid inputs
separately. Never silently omit a case.

The validity file uses explicit rewrites for every true equation and
`decide` for the negation of each false equation. The rewrite plans use
two named conversion proofs, `Array.toList_extract`, the two round-trip
lemmas and `List.drop_take_self`. The validity file and successful replay
must each exit 0 and report axiom dependencies for all named proofs.

Run `python3 -B family.py` here to print the frozen metadata without
invoking Lean. It compares the new left sides to the prior 92 development
rows, 100 held rows and 77 initial rows, including all 62 chains. It strips
parentheses and spaces and coalesces the array names and index variables.
This is a syntax check. Related expressions may still share subterms or
state mathematically equivalent facts.
