# Batching prior work (Haiku Explore, 21:03 CST Nov 25)

Owner 21:00: check PRs in every state for every batch design effort before L12 slice 2.

Done: seven batching efforts. Newest is the consultant batch (effort 7, PR 3993). All file:line refs are on origin/main under /Users/shivinate/Developer/claude-settings/.

1. Early integration branches (Sep 22 to Oct 3): PRs 107, 166 (rule), 234 to 260 (integration/batch-1 to -7). All merged. Main effect of PR 166 unknown.
2. Batch-runner "Batch N" PRs (batch-26, PR 1285, to batch-137, PR 3191; Nov 6 to Nov 13). About 237 PRs have a batch-N head, 141 merged. Decision docs/decisions/batch-freeze-lane-set.md (done). Enforce step "doing" on roadmap ref.
3. Express batch (ruling R65): PR 3278 merged (7 lanes), PR 3277 closed unmerged. Decision docs/decisions/express-batch.md. Steps r65-express-batch and express-combined-pr, both done. On main.
4. Hand-built combined PRs (combine-g1 to g1w, c1, d1, d2, clear1 to 3; Nov 13 to 15): 33 PRs. Merged: 3435 (19 lanes), 3439, 3451, 3527. The rest closed unmerged, many as rebuilds. Merged ones are on main.
5. Rolling combine train, dry tool, tournament (Nov 13 to 22): decision docs/decisions/session-tiers.md:109, :123, :127. Merged: 3341, 3392, 3576, 3585, 3740, 3742 (--build), 3744, 3775. Open: 3379. Tool merge/combine_train.py on main; threshold merge/merge.py:3193. Tournament step "doing" on roadmap ref, "not built" on main.
6. Merge-tool batch build: PRs 1788 and 1815 closed unmerged; 2951 merged (Nov 12); 2871 closed; 3252 open draft. Step merge-builds-batches "ready".
7. Batch-runner hat for a non-runner session: PR 2701 closed unmerged (step solo-batch-hat "doing"). Newest is PR 3993 (below).

Conflicts:
- Rolling train's carve-out lets batches fold while main's CI runs, which breaks the freeze rule's "never causes a rebuild" (docs/decisions/batch-freeze-lane-set.md:12).
- Effort 6 and effort 5 both build an integration branch. merge/merge.py:188 points at the tool's --build.
- Tournament and rolling train both fold members in rounds under the same Nov 20 ruling.

Newest: PR 3993, branch batch-nov25-consultant. Open draft, created Nov 25 20:55 CST, 26 ready lane PRs. Not on main.

Deviations: local refs not fetched. origin/roadmap is dated Nov 19, six days behind main. It marks combine-train-build "todo" though PR 3742 merged Nov 21. Counts come from a title-or-body filter, so approximate. Branch counts: 133 archive/* names, about 195 non-archive.
Input Needed: none.
Next: none.
