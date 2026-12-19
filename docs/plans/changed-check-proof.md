# Plan: option a of step `check-judged-by-main-copy` (a lane that changes a check must prove the change)

Status: plan only. Nothing is built. Owner pick: page item 1004, option e (ruling `own-1004-e-plan-a-first`, 20:12 CST Dec 7, 2026): plan option a first, bring the plan back before any build.
Written by a Plan agent (opus). Counts below were read from the repo at 20:2x CST Dec 7, 2026; anything not run is marked unmeasured.

Option a, as the page words it: require a red fixture or a killed mutant for any changed check. A lane that changes a check must show a test that fails on the old check, or a mutant of the new check that its test kills. The merge refuses without it.

## Premises
| # | Premise | Source | State |
|---|---|---|---|
| 1 | Lane lint judges a changed check by the lane's own copy | item 1004 context | Holds. The lint tree is the merge commit (merge/merge.py:4984-4990); `ci-job checks --lint` runs on it (merge.py:5006). |
| 2 | Option a gives "proof that the check works, whichever copy is read" | item 1004 gain line | Fails. A lane that weakens a check and adds a case for the weaker verdict passes the red-fixture route. The mutant route passes once any mutant of the new lines dies. Real gain: each change to a check carries a case that pins it, and a reviewer reads that case. |
| 3 | "The merge refuses without it" can live in lane lint | item 1004 | Fails if lane lint is the only home: a green `all-jobs-passed` rollup skips lane lint (merge.py:42-46). A step in CI job `checks` meets both proofs. |
| 4 | How many checks have no fixture is uncounted | item 1004 lose line | Counted below, in three tiers. |
| 5 | Mutation testing of changed lines only reports | audit read, Dec 5 | Holds. `--changed` exits 0 whatever the share (hooks/mutate_guard.py:44-47); it runs only on `batch-` PRs (checks.yml:3026-3034). |
| 6 | The guard needs an incident | rule `building-guard-needs-mistake-or-grant` | Unknown. Holds unless the owner's words on item 1004 ("isn't A the only correct answer") count as his own ask. No incident found; none searched for. |
| 7 | A simpler route exists | repo read | Holds. `lint/check_red_run.py` already requires a `Red-run:` trailer on commits that add test lines (checks.yml:270-274). Self-reported, not re-run. |

## Goal
A lane that changes a lint check shows one of two proofs, or its merge is refused:
- Red fixture: a test that fails on the old check.
- Killed mutant: a mutant of the new check that its tests kill.

## Measured facts
- Population: `ls lint/check_*.py` gives 33 checks. 28 run as steps in checks.yml. 5 do not: check_ios_mockup, check_ledger, check_list_lines, check_standin_signatures, check_tool_pins. Where those 5 run: unknown.
- Tier 1, a suite beside the check (`lint/test_<stem>.py`): 33 of 33. None lacks one.
- Tier 2, the suite has a case that expects a failure (grep for `returncode ==/!= 1|2`, `FAIL`, `problems`; a proxy, not a red count): 32 of 33. `test_check_claude_md_size.py` has 0, because that check only warns.
- Tier 3, the suite kills a mutant of the check: measured for 1 of 33 (check_silent_undo, 6 of 10 killed; docs/decisions/mutation-report-scores-suites.md:41). Unmeasured for the other 32; the run writes outside the scratchpad. Command: `python3 hooks/mutate_guard.py --report --only <check>`.
- Frequency, last 300 first-parent merges on main (Dec 2 to Dec 7): `lint/check_*.py` 15 PRs; other CI-run `lint/*.py` 19 PRs; `hooks/guard*.py` 46 PRs.
- Last 50 merged PRs that touched a `lint/check_*.py` (Nov 17 to Dec 7): 43 also changed the beside test; 7 did not (#4216, #4169, #4036, #3911, #3878, #3856, #3550); 49 carry a real `Red-run: ... failed on <sha>` trailer (not tied to the check's own suite); #4216 carries none; 7 added a new check. Sorting the 50 into red fixture / mutant / refused: unmeasured (build act 0).

## Design
- Which change counts: a `lint/check_*.py` the PR adds, modifies or renames, read with `git diff -M base...head`. A rename pairs with the old copy (closes the earlier reviewer's finding 4). No proof needed for a comment-only change (`comment_only()`, lint/comment_only.py:111) or a deleted check. Scope is open choice 1.
- Red-fixture proof: copy the head tree, lay the base's copy of the check over it, run each suite the selector names (`mutate_guard.py --tests-for`, hooks/mutate_guard.py:5500). At least one must end in class `assert` (`classify_run`, hooks/mutate_shared.py:839); a crash is not a red (test-practices P3). The green run on head is not repeated (`roles-each-layer-proves-once`, P10). The copy is made by remolding `bin/red-run` with an op that lays one path from another commit (`export_tree`, hooks/tree_export.py), in a temp copy, so the lint tree never goes dirty (the earlier build's finding 1).
- Killed-mutant proof, used only when no red fixture is found: make up to N mutants of the added lines (`ast_mutants(lines=...)`, mutate_shared.py:763), run them on the same suites (`run_mutants`, mutate_shared.py:520); at least one killed with an `assert` red.
- Fixed rules: a new check can use only the mutant proof (a missing module is a crash). A hunk that only deletes lines has no line to mutate, so only the red-fixture proof applies (the loosening case). A timeout or unreadable read is unknown, never a pass.
- Hook-in: new file `lint/check_changed_check_proof.py`; a PR-only step in job `checks`, shaped like the "Red-run trailer" step (checks.yml:270-274); a scope flag in `.github/scripts/ci-scope.sh`. Lane lint runs it through `ci-job checks --lint` (merge.py:5006; bin/ci-job:114 and 379 read `pull_request` as true when a base is given). CI runs it in job `checks`, which `all-jobs-passed` needs (checks.yml:4011-4017). So `merge/merge.py` needs no change; the saved-PASS key already holds head, tree and base (merge.py:4902, 4997). The file name must not contain "mutate", or `ci-job --lint` leaves it out.

### A lane that fixes a broken check
- Fixes a false alarm (loosens): its "good input passes" case is red on the old copy. Passes by red fixture.
- Catches a missed defect (tightens): its "bad input FAILs" case is red on the old copy. Passes by red fixture.
- Fixes a crash: a suite that runs the check as a subprocess and asserts the exit code gives an `assert` red. A suite that imports the check gives a crash, so the lane falls to the mutant proof.
- Fixes a platform-only break (#4216; red on Windows only): the old copy reads green on macOS and Ubuntu, so the lane falls to the mutant proof. Whether that passes: unmeasured. If it fails, the lane is refused (open choice 4).
- Refactor with no behaviour change: no red possible; only the mutant proof can pass it.

## Cases (these become the suite's cases)
1. Weakened check, no new case: FAIL.
2. Weakened check plus a case for the weaker verdict: PASS (the gap in premise 2; a reviewer reads the case).
3. Comment-only change: PASS.
4. Rename plus weakening: judged against the old path's copy.
5. New check with a killed mutant: PASS; with no kill: FAIL.
6. Hunk that only deletes lines, with no red: FAIL.
7. The #4216 shape: falls to the mutant proof.
8. Suite selector or base copy unreadable: unknown, exit 2.
9. Suite times out: unknown.

Gaps that remain: a changed helper a check imports (e.g. `lint/_clause.py`, `lint/layout.py`) is not a "changed check"; a lane that edits `check_changed_check_proof.py` itself is judged by its own copy; a lane that weakens a suite only, leaving the check alone, is covered by P9 and review alone.

## Build steps (after the owner approves; order)
0. Replay (measurement agent): run the rule on the 50 PRs above; sort each. Cost unmeasured; about 50 suite runs.
1. test-author: `lint/test_check_changed_check_proof.py` with cases 1-9; red on a stub check that always passes; trailer `Case: new: none covers changed-check proof` (P12).
2. builder: `lint/check_changed_check_proof.py`, the `bin/red-run` remold, the checks.yml step, the ci-scope.sh flag; lint/layout.json registration unknown.
3. reviewer with `Guard or check: yes` (pr-review-record).
4. record-writer: decision record `changed-check-proof`, with a Cost sentence pinned by a test (`check_cost_pins`).
5. Archive branches `lane/check-judged-by-main-copy` and `lane/check-judged-by-main-copy-tests` (they build option b; `shared-trees-archive-then-delete`). Red case 7b2d62ce30 tests main's copy, so it is not reused.

## Check that proves it done
- `verdict python3 lint/test_check_changed_check_proof.py` green, with its red run on the stub recorded.
- A throwaway branch that weakens `check_glossary.py` with no new case FAILs at `merge --lane-lint` and in CI job `checks`.
- The step-0 replay matches the expected sort.

## Cost and risks
- Red-fixture proof: one suite run per changed check; 15 of 300 PRs would pay it; suite runtime unmeasured.
- Mutant proof: unmeasured for lint suites; the only measured figure is guard.py, 10 mutants in 978 s (checks.yml:3034).
- Risks: a platform-only fix is refused when no mutant dies; a flaky suite hides a red; a missed scope flag skips the step silently; it overlaps `roles-each-layer-proves-once` (adds a second proof layer at merge); the gaps above.

## Open choices for the owner
1. Scope: a. `lint/check_*.py` only (15 of 300 PRs; lowest cost); b. a plus other CI-run lint files (+19); c. b plus `hooks/guard*.py` (+46).
2. Proof form: a. re-run at merge (option a as written); b. the simpler route: extend `check_red_run.py` to require a `Red-run:` trailer naming the changed check's suite on the base (near-zero build, self-reported; 49 of 50 recent PRs already carry one).
3. Mutant rule: one killed mutant per check, or one per added hunk (stricter, more runs).
4. Platform-only fixes: refuse; accept a `Red-run:` trailer that names the platform; or leave to the owner's typed override.
5. Unknowns: may `--lint-unknown-ok` lift an unknown of this step? A timeout or hang never lifts.

Departs from: today lane lint passes a check the lane changed by the lane's own copy, with no proof (merge/merge.py:4984-4990).

## Refuter verdict (opus, read the task and this plan only): revise

Refuter: refuter opus, 2026-12-07, revise (run a82291e317fdda34a)
- Missing premise that fails: a merge-time re-run of a red run is a second proof layer, which rule `roles-each-layer-proves-once` and test-practices P10 say is not needed (the test-author's recorded red run is enough). The plan filed this as a risk; it is a clash with a standing rule and needs the owner's grant.
- Simpler route: open choice 2b (extend `lint/check_red_run.py` to require a `Red-run:` trailer naming the changed check's suite). One home, no new check, no suite runs in CI; gives up re-running (self-reported) and the mutant route. The refuter says to lead with 2b, or argue why the re-run is worth the clash.
- Count fixes: 4 checks name their suite without the `check_` prefix (check_layout, check_standin_signatures, check_suites_have_main, check_tests_set_config); the design's selector still finds them. Of the 5 checks not run as steps: ios_mockup, ledger, list_lines, tool_pins run only through their own suite steps; standin_signatures appears in no workflow. "How many checks have no red fixture" stays mostly unmeasured (tier 2 is a grep proxy; tier 3 measured for 1 of 33).
- Missing case: a lane that adds a name its suite imports crashes the old copy at import, which is not a red, so ordinary tightenings fall to the mutant route (cost unmeasured).
- Cost gaps: selector and suite cost unmeasured (`--tests-for lint/check_standin_signatures.py` did not finish in 120 s); the new step gets ci-job's default hang stop, and whether a mutant run stays under it is unknown.
- Extra act: build step 5 (archive option b's branches) is not needed by the task; wait for the owner's pick between a and b.
