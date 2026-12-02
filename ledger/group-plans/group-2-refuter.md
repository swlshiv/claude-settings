**Verdict: HOLDS WITH CHANGES (revise).** No premise fails in a way that changes an item's fate. One claim is wrong (a test the plan would add already exists), one cost figure is wrong, and item A has a simpler route.

**Extra parts in the brief:** none. I checked everything against origin/main 6ada05f809.

**Premises**
- P1 holds: owner-decisions.md:22, PR 3803 merged as commit 2cffa1c78e, code at hooks/guard_merge.py:115.
- P2 holds: owner-decisions.md:168-169, docs/map/merge.md:7.
- P3 holds. `confirm` reads the proven head's checks (merge/merge.py:5936), sets `pending_lifted` at :5940 before that read, and refuses at :5953. It reads the live head only after a green proof, at :5954-5959. Draft-skipped states come from :2036-2040 and :2042.
- P4 holds: merge/merge.py:5689 and :5695, with `--ready` at :8642. The debt does cite stale lines (:5571, :8550). P5 holds: owner-decisions.md:232. P6 holds.
- The plan calls item A "not a departure". That fails in wording. docs/decisions/merge-needs-current-base.md:15 says "A pending or red proven head refuses" (stale: see decision merge-needs-current-base, now a finished red run refuses, except an older lane commit's failed run under a green live head whose own `checks` job passed), and the fix changes exactly that. Add a non-blocking "Departs from:" line, backed by rule `git-integration-branch-merge` (each PR merges on its own green run).
- The cost claim fails. Line :35 does not say "2 GitHub reads"; it says "one read of the head's run". On the defect path the plan's route makes 2 reads, not 3.
- Minor line drift: `open_merge_worktree` is called at :5670, not :5669. The report-guard test is at lint/test_report_guard_landing.py:192-193, not :191.

**Simpler route for item A.** Reorder instead of adding a fallback. When the proof is not the live head, read the live head first; that read already exists at :5955.
- Live head green: it is the proof, and `pending_lifted` stays off.
- Live head red or unknown: refuse, as at :5956-5959.
- Live head pending: judge the proven head as today.

This needs no new read and no new helper; preview :5241 calls the same few lines. On the defect path it makes 1 read, not 2, so the cost line needs only rewording. It gives up nothing: a green proof under a pending live head still carries. Put the reorder before the lane-lint lift at :5942-5947. Otherwise a pending proof lifted by a lane-lint PASS sets `lint_lifted` and blocks the heal at :5967, even when the live head is green.

**Gaps**
- Unneeded act: the "new control: a red live head over a green proven head refuses" already exists. Name `test_a_clean_main_merge_above_a_green_head_refuses_on_its_own_red_run` (merge/test_merge.py:11253) and `test_a_page_only_heal_above_a_green_head_refuses_on_its_own_red_run` (:11265) as controls instead.
- Scope widening, not flagged by the plan: the gripe asks only for a draft-skipped proof under a green live head. The plan also accepts a red proof under a green live head. That is defensible, because the live head's own run proves the tree that merges. But the brief and the reviewer should say so.
- Item B harm is overstated. `checks.yml` sets no checkout `ref:` (46 checkouts), so the ready run tests the PR's merge ref with main. A merged-tree lint failure therefore costs one wasted ready run, not a bad merge. That is still worth the lane, at lower priority. The other route for B, refusing draft `--confirm` on a head behind main with a "run --ready" remedy, departs from docs/decisions/records-index-at-merge.md:12 ("is not refused"). It is no simpler than the plan's option (b).
- Items C and D close correctly. The facts file says "OWNER'S CALL" at :272; queue group 18 exists at queue.md:102.

Files:
- /Users/shivinate/Developer/claude-settings/merge/merge.py
- /Users/shivinate/Developer/claude-settings/merge/test_merge.py
- /Users/shivinate/Developer/claude-settings/docs/decisions/merge-needs-current-base.md
- /Users/shivinate/Developer/claude-settings/docs/decisions/records-index-at-merge.md
- /Users/shivinate/Developer/claude-settings/docs/debts/draft-confirm-merged-tree.md
- /Users/shivinate/Developer/claude-settings/.github/workflows/checks.yml