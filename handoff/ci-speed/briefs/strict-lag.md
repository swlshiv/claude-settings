# Lane `lane/strict-counts-lag`: a strict run counts what the start line lists

Read briefs/common.md first. Base: the reviewed head of lane/compliance-leftovers (the parent session names it in the prompt), because both change `lag_items`.

**The pick.** `compliance_probes.py strict <child>` counts each item of the `lag` group as a miss. Taken by the session on Dec 24, 2026, after a refuter: "holds with changes". Its changes are points 1 to 5. The reason: one command then gives the whole verdict. Today a strict pass says nothing about a merge that runs no test, a check name that no step has, or a repo missing from the child list, and three texts tell the reader to check a second list by hand. No owner ruling decides it (decision strict-run says only "not yet").

1. **The advice on a pinned file clashes with skill ci-hygiene** (SKILL.md, the `ci-action-pins` row). The start line says "follow stable, or say why". The skill says: read the file from the folder that a `uses: ...@stable` step downloads, and a job that holds signing secrets keeps its pin only with the owner's grant. A comment that the repo writes itself is its own exemption, which strict counts as a miss (decision strict-run). So:
   - the fix text names the skill's way first;
   - the start line keeps `pinned on purpose` for a comment that gives a reason, and stays quiet about it;
   - strict prints each `pinned on purpose` line, and counts it as a miss unless the comment cites an owner's grant with its date. Use the form that the exceptions list already asks for a grant, not a new one. The reason text for a miss says that the owner's grant is what is lacking.
   Real cases: degen testflight.yml:62 (reason, no grant), home testflight.yml:139 and mailaudit testflight.yml:110 (signing jobs, no reason), home checks.yml:76, degen checks.yml:242 and ios-adblock checks.yml:118.
2. **Grade each item.** `lag` lines carry no grade, so strict would count one miss for the whole group, and an exception row such as `lag: kind` would excuse nothing and then read as "passes, delete the row". Print `<name>: gap - <fix>`. hooks/child_start.py `lag_line` reads the names and the `unknown` form: keep both right.
3. **"No test on merge" in a private repo that waits for its CI.** The item fires only while `merge.requiredChecks` is "none", where the `ci` group already gives a known gap. When `ci_waiting` is true, strict leaves this one item out and says so in one line. The start line keeps it.
4. **A listed step in the wrong job.** `lag` accepts a bare `readyChecks` name that any job holds. The merge tool looks for a bare name in the job `checks` only (`ready_job_groups` in merge/merge_ready_pass.py). Read it as the merge tool does, through its reader or a shared one.
5. **`kind` in a repo with both an iPhone app and web files** (degen, home, mailaudit): `kind` takes one value. Say in the fix what a repo with both writes: `kind` "ios" and a `devices` list that holds both Duo poses. Check what else reads `kind` and `devices` first (hooks/blind_brief.py treats such a repo as iOS).
6. A repo with no rolled-out mark is named by `layout` and by `lag`. Count it once.

The texts that say strict leaves `lag` out: decision strict-run, the module docstring, the comment at NOT_STRICT, and skills/compliance-check/SKILL.md. The test `test_a_clean_child_with_every_row_read_passes` asserts that lag never runs: the pick above rules that out, so re-point it, red then green.

Red cases: a lag miss fails strict; a lag unknown makes strict unknown; each point above. Then run strict's `lag` part on the six child clones (read-only) and list the items.

7. hooks/session_start.sh, the header (it was put back to main's words, because PR 5808 rewrites the same lines): once PR 5808 is on main, say in the header that a child repo gets the standing grants and the missing setup, and that a folder with no git tree gets the grant names too. The header stays under the hook catalog's 1000 characters.

Base, named: a5d8c66594a32a4c88ab708d4d74c281ccb3c988, the head of PR 5849 (lane/compliance-leftovers, reviewed). Two small findings of its fix check go here too:

8. **One fact for "CI is on".** `ci_off` in lint/compliance_probes.py is one function, but its three callers give it three inputs: `ios: ci checks` looks at every workflow, `queue-ready` only at the rollup workflow, `pull-request` passes a constant. A private repo at "none" with a rollup workflow that has no `pull_request` trigger, and another workflow that has one, reads known gap in two rows and a gap in the third. Give all three one repo-wide fact: does any tracked workflow have a `pull_request` trigger. `edited-tests` reads the known gap too: give it the same fact. Then the `ci_off` docstring and the debt private-no-ci-passes-compliance say what the code does.
9. **The advice of "no test on merge"** names only the `env` and the script of a step. bin/ci-job must also be able to read the step's `if:` (no matrix value), and runs no step of a job with a job-level `env:` or `defaults:`. Say both in the normal line, short. degen's steps with `matrix.shard == 1` in their `if:` are the real case.

Lane lane/shared-row-by-path (briefs/shared-row.md) changes `main_strict` and the class `Exceptions` at the same time. Keep your edits there small, so that the later merge of main is easy.

## Fixes of round 1 (FAIL at 12343f43bfb855f37331a5c4759fd6f80bd61ab5)

F1 (blocks). **Strict passes a merge that runs no test.** `lag_left_out` drops "no test on merge" when `ci_waiting` is true (private, requiredChecks "none"). Its reason, that the `ci` group gives that wait as a known gap, is false once a workflow has a `pull_request` trigger: `ci_off` then gives no known gap. A private child with requiredChecks "none", a `pull_request` and `merge_group` workflow and no test step passes strict today, and that is the likely state of a CI-on commit that forgot requiredChecks. Fix: leave the item out only while `ci_off` itself says that CI is off. A Strict case (private, none, a `pull_request` trigger, no test) expects the miss. The existing "waits" fixture has no `on:`: give it one with no `pull_request` trigger. The decision bullet and the docstring say the same.
F2. **The date form of a grant.** The two messages say "no owner's grant cited with its date, time and quoted words". `full_grant` takes only `YYYY-MM-DD HH:MM` and a double-quoted string. Name that form in both messages, with a short example.
