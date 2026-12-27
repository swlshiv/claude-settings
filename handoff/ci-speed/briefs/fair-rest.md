# The other compliance rows that judge a repo wrongly: three lanes

Read common.md first. The full findings, by id, are in ../qs/comp-items.md. A refuter read the choices: where this brief differs from fair-ios.md or fair-ci.md, this brief wins.

| Lane | Parts | Starts from |
| --- | --- | --- |
| `lane/fair-app-rows` | A | origin/main |
| `lane/fair-rows-rest` | B and C | origin/main |
| `lane/queue-row-narrowed` | D, E and F | origin/lane/strict-exceptions, with origin/lane/lane-lint-names-unrun merged in |

Build only your lane's parts. PR 5801 (branch lane/fair-rows-first) changes the rows `ci runner` and excel, and the old notes file: leave those functions alone.

Files: lint/compliance_probes.py (the functions named here), lint/find_copies.py, lint/check_agent_models.py, their tests, docs/decisions/compliance-defined.md, and the sentences of skills/compliance-check/probes.md that a change makes false.

Part A, app rows (fair-ios.md points 4, 6, 7, 8, 9, 10; point 5 is dropped):
1. `token file`: a file that says another file "is generated from this file" is a source (q_max).
2. `ci checks`: count only a real compile or package test, in a job that can run on a ready pull request with no label.
3. `slow tests` with a tracked `.xcodeproj` and no project.yml: read the scheme's test targets (home).
4. A needed file that cannot be read is `unknown` in lanecap, playwright and ios.
5. `ship path`: expand Make variables before the match.
6. The shared Excel actions: match the claude-settings repo by its constant.

Part B, CI and text rows (fair-ci.md points 2 to 7, and point 1 changed):
7. `draft-skip`, a `run:` step on a draft: resolve the command first, Make targets with `make_recipes` and `expand_make_vars`, npm scripts from package.json. Pass only when every resolved command is on one short list of known light commands (linters that start no test, no build and no browser). A resolved heavy one is a gap. Anything else stays unknown, and the line names the step. Real case: banchi's draft job `checks` runs `make unit`, which starts a browser suite: that must never pass. `ci_heavy` returning False is no proof of light.
8. `!draft && startsWith(github.head_ref, 'x')` is False on a draft (q_max).
9. `stamp` in `CI_DRAFT_LIGHT_USES`, only after you read that its draft mode starts nothing heavy.
10. `supersede` reads the same child files as `restates` and `aligned`.
11. `scorecard` refuses an empty pipe before it writes.
12. `find_copies`: the helper that is meant to be copied is no miss; a file that says it is vendored or copied from claude-settings is a copy, also when it drifted (q_max `.claude/hooks/reference-transaction`).
13. A child that cites a `rule:<id>` that is no live anchor and no anchor of its own holds a dead cite (q_max d-289).

Part C, two mechanical rows in place of a hand reading:
14. **Shared checks.** An item in the `ci` group: one list, in this file, of the shared actions a repo of each shape should call at `@stable`: `ste-lint` and `claude-md-cites` for every repo with Markdown and CI files, `zizmor` for every repo with a workflow, `code-check` for a repo with code the action reads. A missing one is a gap that names the action (ios-adblock has no ste-lint). Leave out advisory actions such as `silent-undo`.
15. **Agent files.** `strict` calls `check_agent_models.py` on the child's tracked `.claude/agents/*.md`. A repo with none is n/a; today the lint crashes there.

Prove each changed probe on the six clones, before and after, and put the table of changed lines in the report. No line may turn from a true gap into a pass.

Part D, the merge queue row (picked 20:03 CST Dec 24 after a refuter, agent a531cb6c3bdc68ff8; no owner ruling decides how the probe grades it; decision child-ci-split says that narrowing is wanted):
16. **`queue-ready`, a step narrowed by a scope output.** Such a step is ready when all of these hold, and stays unknown otherwise:
    - The only unread part of its `if:` is `needs.J.outputs.O != 'false'`, or `env.WORK == 'true'` where the job's `WORK` is `needs.J.result != 'success' || needs.J.outputs.O != 'false'` (the shipped Mac form, skill ci-hygiene, platforms.md). With O set to '' and to 'true', the step must run.
    - The job has `!cancelled()` or `always()`, or the rollup itself needs J.
    - J runs on merge_group and maps O to a step S that runs there. S has an `env:` value that `ci_base_value` reads as non-empty on merge_group, and its script expands that variable (`ci_uses_in`).
    - The pass line says "narrowed by J.O; its script is not read", and the docstring states the limit.
    Red case that must stay unknown or be named by the limit: `BASE` is set and the script prints `slow=false` on merge_group.
17. **Two other causes of unknown there.** A step whose `if:` tests only a `matrix.` value runs in one leg: it is ready when some leg of the matrix runs it. A step whose `if:` is plainly false on merge_group because it is for a push only is excused when the rollup does not depend on it.
18. **A new hand row** in skill ci-hygiene, "Audit a repo": "Where a scope output narrows a queue run: does an unread or empty diff, or a failed match command, turn everything on, does the script treat merge_group as a diff event, and does a check compare each path list with the files the suite loads, both ways? <!-- hand:ci-queue-narrowing n/a -->"
19. **Our own template.** skills/ci-hygiene/snippets.md 3a has `grep ... || slow=false`. A missing or invalid pattern file makes grep exit 2, and that also gives false, so tests are skipped in silence. Only exit 1 may set false. Fix the template, and show it with a missing and with an invalid pattern file.
Real cases: mailaudit (native, screens, matrix.shard), banchi (already-passed, zizmor, design-check).

Part E, small leftovers of PR 5789 (round 2, none blocks):
20. merge/merge_lane_lint.py run_shared_touched: the last `except` drops the collected fails and unpicked lines, so a FAIL becomes a liftable unknown. Return them, with the error added to the unknowns.
21. The same file, pass_notes: the other-workflow lines print last and fall into "and N more". Print them right after the fix lines.
22. bin/ci-job, the job reader: a job key with quotes or a trailing comment is not seen, and its steps print under the job before it.
23. docs/notes/lane-lint-skips-npm-test.md: say "names up to 12 such steps and counts the rest, or says `unknown if` for a job it cannot read".

## Part F: small findings of the review of lane/strict-exceptions (round 1 PASS at 995a54b332, all non-blocking)

24. `Exceptions.apply` keys a row by `group: item`, so one row covers that item in every file. Say so in decision strict-run. Refuse `paths` on any row but `test-pick: shared`.
25. `own_rows`: skip the stale line when the row's group is in `unread_groups`.
26. Add a case that loads the shipped lint/compliance_exceptions.json and asserts that it has no fault. This lands before the first row does.
27. `shared_within`: name each listed path that the `shared` line does not print, when that list was not cut.
28. `grant`: require a quoted string and a time, as the record says.
29. `Exceptions.fault` accepts an item name that no probe prints. Check it against the probes' own item names if one constant holds them; else keep the limit that the decision states.
