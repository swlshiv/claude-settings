# Lane `lane/fair-rows-ci`: compliance rows a good CI cannot pass, and rows that pass too much

Files: lint/compliance_probes.py (functions named below only), lint/find_copies.py, lint/test_compliance_probes.py, lint/test_find_copies.* . The skill text is another lane's: name in the report each sentence of skills/compliance-check or skills/ci-hygiene that your change makes false.

Ids: run-a-3, p3-4, p3-5, run-b-10 (draft-skip); p2-6 (supersede); code-6 (empty scorecard); p3-7 (meant-to-copy helper); p2-3 (retired rule ids); and the vendored-copy miss below.

1. **`draft-skip`, a lint job on a draft.** Decision `child-ci-split` tells a child to run its lint jobs on a draft, and the probe can only answer unknown for a `run:` step there. In a workflow that uses `queue-scope@stable`, a `run:` step on a draft that `ci_heavy` does not flag, in a job that is not on a Mac, whose `if:` has the split's lint form, passes. State in the docstring that a test hidden in such a step is not seen. A heavy command there stays a gap. banchi's five lint jobs are the real case: run it on them.
2. **`draft-skip`, `!draft && startsWith(github.head_ref, 'x')`** is False on a draft whatever the second term is. Treat such a `startsWith` on a context value as a boolean that is tried both ways, as outputs are. q_max is the real case.
3. **`CI_DRAFT_LIGHT_USES`** lacks `stamp`. Add it only after you read that its mode on a draft is a check and starts nothing heavy.
4. **`supersede`** skips child rule files that `restates` and `aligned` read. Use the same file scope function in all three, and widen decision `compliance-defined` to match.
5. **`scorecard`** with an empty or failed pipe replaces the file with an empty table and exits 0. Refuse before the write when no group line came in.
6. **`find_copies`**: `testing/skip-locally-fail-in-ci.mjs` is meant to be copied (skill ci-hygiene says so), so it is no miss. And a file whose first ten lines say it is vendored or copied from claude-settings is a copy, even when it has drifted: q_max `.claude/hooks/reference-transaction` line 2 is the real case that is missed today.
7. **Retired rule ids.** A child that cites a renamed or deleted `rule:<id>` holds a dead cite, and no probe says so (q_max d-289 cites `rule:git-one-entry-per-question`). In the `words` or `supersede` group, whichever already reads the ids, list a `rule:<id>` cite in the child's tracked Markdown whose id is no live anchor, with its new name when the glossary's retired table has one. A child's own rule anchor is no miss.

Then run each changed probe on the six clones, before and after, and put the table of changed lines in the report. No line may turn from a true gap into a pass.
