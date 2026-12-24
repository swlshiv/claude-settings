# Waiting-page lane: state at the move to the cloud, 01:00 CST Dec 24, 2026

This folder is a hand-over on `wip/page-exact-copy-tests`. It is not for merge. Delete it before that branch's tests go into a pull request.

The owner paused the lane at 22:31 CST Dec 23. The work below waits for his "resume".

1. Failed-read fix, #5604, draft, head 383606dbdee. Its checks are green. Round 1 passed (code and design) on 57875b9fca4, and the record is posted there. The head only adds a clean merge of main. Next: `merge 5604 --ready`, mark it ready, wait for green, `--confirm`, then the after-merge step. Then Triage republishes the page.
2. Find box, #5614, draft, head 75d08f4aed4. It sits on #5604 and merges after it.
   - Round 1 failed on 521c190b1a5, and the record is posted. The findings are fixed in 229efa2641b (cases) and 75d08f4aed4 (page). On the Mac, 5 cases failed on the old page and 30 passed on the fixed one.
   - The CI job "Linux: lint checks" is red on 75d08f4aed4. Nobody has read the cause yet.
   - A code fix check and a design fix check were stopped before they reported. Run both again.
   - After the merge, delete docs/notes/page-list-search.md, which is on docs/page-git-lockstep.
3. Exact git copy. The brief is page-exact-copy-build-brief.md, and page-exact-copy-workflow.js holds the agents' prompts, with Mac paths to change. The code branch is build/page-exact-copy (9dc9a26329b: the ruling's record with main merged in, no code yet). The unfinished cases are commit a7d3fde6385 on this branch. #5611 and #5613 are another session's and touch the same files.
4. Plumbing check. Still open: a yes from the owner to delete the private test copy of the page, and choice 7 on page card 1249 (a row he closes with a typed, unsent reply).
5. Clean-up. The branches ci/page-list-search, ci/page-list-search-2 and ci/page-list-search-3 stay on GitHub, because of docs/notes/red-run-refuses-pushed-commits.md (on #5614).

Rulings this work rests on: docs/decisions/page-moves-off-claude-artifacts.md on build/page-exact-copy (the page and git are one and the same), and docs/decisions/machine-load-brake.md on main.

waiting-page-nits.md lists small faults not yet filed. waiting-page-return-path-plan.md is the approved plan whose part P3 is `step:return-path-p3`.
