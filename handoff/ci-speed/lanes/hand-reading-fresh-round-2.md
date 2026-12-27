# Lane hand-reading-fresh-round-2: what each finished stage returned

In order: plan, refuter, red tests, build, review, fix tests, fix, fix check, as far as the lane came.

## Stage 1

### head
78b9043b92f8c1496a9b78bac3985ed747c1705c

### report
Done: BUILT. Pushed 78b9043b92 to lane/hand-reading-fresh. Worktree: /home/user/claude-settings/.claude/worktrees/wf_e26f2399-9f6-1. File: lint/test_compliance_probes.py.
- extended HandFresh.test_a_shipped_row_goes_stale_when_a_file_that_can_break_it_changes. src/routes.tsx and tools/added.py must make design-records and cited-id-names stale. Red on 8a5fc81b577: 3 subtests, one per row plus the list/sample equality; the other 9 HandFresh cases pass. check_red_run passes.
- Builder: drop `reads:` from both markers, skills/compliance-check/probes.md:58-59. Green after that fix is unchecked, and no mutant was run.
- The other 24 lists: no change needed, judged by reading each row on this head. Main widened the words of no other listed row.
Deviations: cheap-lints --diff is unknown (load brake, none of the rows ran). The HandFresh run took 702 s under load.

### unknown
[
 "cheap-lints --diff origin/main did not run (load brake)",
 "Green after dropping the two lists: not run"
]

## Stage 2

### head
bcebd7ce17fdcc4a76b4c912e84e11d18c866815

### report
Done:
- BUILT. Pushed bcebd7ce17 to lane/hand-reading-fresh. Worktree: /home/user/claude-settings/.claude/worktrees/wf_e26f2399-9f6-2.
- F1 and F2 fixed: the `reads:` list is gone from design-records and cited-id-names (skills/compliance-check/probes.md:58-59). No row text changed. The test-author had already dropped their sample entries.
- The other 24 lists need no change, judged by reading the rows on this head. No record or docstring gives a count of listed rows.
- ProbesRows, HandRows and HandFresh pass (26 cases).
- cheap-lints --diff origin/main: no fail, not a full pass (exit 2). The rows that printed pass include STE lint and Code check; one Skill model rows fixture case was skipped.
Deviations: none.

### unknown
[
 "cheap-lints --diff origin/main: many rows printed unknown (no verdict line or no ci-job line), among them Red-run trailer, Silent undo, Glossary and Map check. The draft PR run is the proof for those.",
 "Rules and records move together: not run, no PR body.",
 "No mutant was run."
]

## Stage 3

### head
bcebd7ce17fdcc4a76b4c912e84e11d18c866815

### verdict
PASS

### findings
[
 {
  "gap": "F1 [Important] design-records list too narrow (round 1): FIXED",
  "file": "skills/compliance-check/probes.md:58",
  "problem": "Fixed. The marker has no reads: list, so any change but the scorecard makes the reading stale. The SHIPPED_SAMPLES entry is gone, and WHOLE_REPO_SAMPLES holds src/routes.tsx (test commit 78b9043b92).",
  "fix": "None.",
  "blocks": false
 },
 {
  "gap": "F2 [Important] cited-id-names list too narrow (round 1): FIXED",
  "file": "skills/compliance-check/probes.md:59",
  "problem": "Fixed. The marker has no reads: list. The SHIPPED_SAMPLES entry is gone, and WHOLE_REPO_SAMPLES holds tools/added.py (test commit 78b9043b92).",
  "fix": "None.",
  "blocks": false
 },
 {
  "gap": "F3 [Nit] other: the lane no longer merges cleanly with origin/main",
  "file": "skills/compliance-check/probes.md:43",
  "problem": "origin/main is now 5ff0e35650. `git merge-tree origin/main bcebd7ce17` reports a content conflict in this file. Main reworded row record-files from 'no added slug over 32 characters' to 'no slug over 32 characters', and its `slugs` probe now also grades late old-note lines. The lane's list `*.md docs .claude` still holds the files that the new words judge.",
  "fix": "At the merge from main, keep main's row words and the lane's marker `<!-- hand:record-files n/a reads: *.md docs .claude -->`. Add no w number: the question changed.",
  "blocks": false
 },
 {
  "gap": "F4 [Nit] other: two .github lists rest on a fact that a script outside .github can change",
  "file": "skills/ci-hygiene/SKILL.md:530 (ci-rollup-needs), :600 (ci-fetch-depth)",
  "problem": "ci-rollup-needs excuses a workflow off the rollup when it 'starts no test'. If a script that such a workflow runs starts to run tests, the reading stays fresh. ci-fetch-depth asks for the step that reads history (step 21). If that step's script stops reading history, the reading stays fresh. Both need an unusual change, so Claude is unlikely to hit them.",
  "fix": "A note in docs/notes/, or drop these two lists (the safe side).",
  "blocks": false
 },
 {
  "gap": "F5 [Nit] other: a ci-done n/a reading can stay fresh after sessions start to wait",
  "file": "skills/ci-hygiene/SKILL.md:583",
  "problem": "Row ci-done depends on whether sessions wait on the repo's CI. That fact is not in .github, for example it can be in CLAUDE.md. An `n/a` reading stays fresh when only that file changes.",
  "fix": "A note in docs/notes/, or drop the list.",
  "blocks": false
 }
]

### unknown
[
 "PASS, round 2 of 3, claude-sonnet-5-6. F1 and F2 are fixed and no Important finding is open. The other 24 lists were read against the row words on this head.",
 "No check was run here. The test commit 78b9043b92 records the red run on 8a5fc81b57, and bcebd7ce17 records ProbesRows, HandRows and HandFresh as PASS (26 cases).",
 "The CI run of this head was not read.",
 "The judgement of five real child merges that the lane brief asks for was not redone. The child clones were read only to list their workflows off the rollup."
]

## Stage 4

### head
3bc76a096053cf4442bc4f16a89da92b596b0ccd

### report
Done: BUILT. Pushed 3bc76a0960 to lane/hand-reading-fresh from worktree /home/user/claude-settings/.claude/worktrees/wf_e26f2399-9f6-4. F4 and F5: in lint/test_compliance_probes.py (about lines 9934-9950), ci-rollup-needs, ci-fetch-depth and ci-done moved to WHOLE_REPO_SAMPLES.
- extended HandFresh.test_a_shipped_row_goes_stale_when_a_file_that_can_break_it_changes. Red on bcebd7ce17: 4 asserts (one per row, plus the listed-rows check).
- Builder: drop `reads: .github` from those three markers (skills/ci-hygiene/SKILL.md). This picks the finding's safe option over a note. No mutant run after the build yet.
- F3 (words only, no case): at the merge from main, keep main's row words and the lane's record-files marker, with no new w number.
- check_red_run printed no failure. cheap-lints: unknown (load brake, no row ran).

### unknown
[
 "F3: merge conflict in skills/compliance-check/probes.md, words only, no case",
 "cheap-lints --diff origin/main: not run, load brake refused"
]

