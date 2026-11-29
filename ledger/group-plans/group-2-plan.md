Plan for group 2 (merge tool proofs) is ready. One item is a real defect on main and gets one lane. A debt folded into the queue item gets a second lane, which can run at the same time. The other two queue items should be closed.

**Premises** (form from decision `premise-format`)
- P1 [notes] Item 1 still lacks a gate that needs an owner yes for the same head. Source: queue :15. **Fails.** The owner redirected the fix into the merge tool on 2026-11-23 14:04 CST (owner-decisions :22). Part 1, PR 3803 (the desktop app's auto-merge switch is judged like any merge), merged 2026-11-24 00:17 UTC (REST; commit 2cffa1c78e). The code is on main at `hooks/guard_merge.py:115`.
- P2 [notes] Item 3 wants a batch proof mode in the merge tool. Source: queue :17. **Fails.** It was settled by ruling r42 (per-lane merge; owner 2026-11-11 13:39 CST; owner-decisions :168-169). The batch route today is a combined PR, built by `merge/combine_train.py --build` (`docs/map/merge.md:7`).
- P3 [notes] Item 2 is real. Source: gripes :232. **Holds** at `merge/merge.py:5936` and `:5953`.
- P4 [notes] The folded case (a draft's `--confirm` checks the head alone) is real. Source: gripes :233. **Holds** at `merge/merge.py:5689` and `:5695`. It is already debt `docs/debts/draft-confirm-merged-tree.md`, which cites stale lines (:5571, :8550).
- P5 [ruling] The PR 959 JSON read bug is excluded; the owner is fixing it. Source: owner 17:02 CST, owner-decisions :232. **Holds.**
- P6 [read] The files are `bin/merge`, `merge/merge.py` and `hooks/guard_merge.py`. **Partly holds.** Neither open fix touches `hooks/guard_merge.py` or `bin/merge`.

**1. Items**
- **A. Merge tool reads the draft-skipped commit under the page commit.** Defect. Still real.
  - Cause: on the default base, `confirm` always walks `proven_head` (`merge/merge.py:5778`) down past the tool's own page commits. It then reads that lower commit's checks (`:5936`, `:5947`) and refuses when they are not green (`:5953`).
  - The lower commit only ever had a draft run. In Banchi that reads `NO_CHECK_RAN` (`:2036-2040`). In claude-settings a draft run skips `all-jobs-passed`, which reads pending (`:2041`). So every `--ready` that pushes a page commit, then a ready run on it, hits this too, not only Banchi.
  - The preview path has the same walk (`:5241-5247`).
  - Fix: one shared reader for "which head proves this PR", called from both `:5936` and `:5241`. When the proven head is not the live head and is not green, read the live head's own state once. If it is green, the live head is the proof: set `proof = info["head"]` and leave `host.pending_lifted` off (it is set at `:5940`). Pending, red or unknown keep today's refusal.
  - This follows merge-practices M3 and rule `git-integration-branch-merge` (a PR merges on its own green run). It is not a departure.
  - Also rewrite `docs/decisions/merge-needs-current-base.md:15` (the proof is the proven head's checks) and its cost line `:35` ("2 GitHub reads", which becomes 3 on this path).
  - Files: `merge/merge.py`, `merge/test_merge.py`, `docs/decisions/merge-needs-current-base.md`.
  - Red test, in the style of `test_red_proven_head_refuses` (`merge/test_merge.py:11194`): the commit under the page commit reads all-skipped, or pending on `all-jobs-passed`, and the live page commit reads green. Today `--confirm` refuses; after the fix it merges. A second case covers the preview line.
  - Controls that must stay green: `:11194` (red proven head, pending live head) and `:11211` (pending proven head). Add one new control: a red live head over a green proven head still refuses.
  - Test practices: P2 (red on 6ada05f809 through `bin/red-run`, with a green control), P3 (the red is the assert, not a crash), P4 (one cause per message).
- **B. A draft's `--confirm` checks the head alone, not the merged tree** (debt `draft-confirm-merged-tree`). Defect, plus a stale record to re-point.
  - Still real: `draft_step` merges main only under `merge_main`, which only `--ready` passes (`merge/merge.py:5689`, `:8642`). Otherwise the ready checks run on the head's worktree (`:5695`).
  - Fix that keeps today's behaviour: on the default base, when the head lacks the tip but merges cleanly and `merge_main` is off, run the ready checks in an `open_merge_worktree` tree (already used for other bases at `:5669`). Push nothing new. This keeps `docs/decisions/records-index-at-merge.md:8-12` ("never merges main"; a clean-merging head "is not refused").
  - Files: `merge/merge.py`, `merge/test_merge.py`. Delete the debt file at merge; that delete is its retire.
  - Red test, the one the debt's Retire line names: a draft whose head merges cleanly but fails a ready check only on the merged tree is refused before the ready mark. Control: the same head on `--ready` stays refused as today. Practices P2, P3, P4.
- **C. PR merged after the merge tool refused it.** Close; no lane.
  - Part 1 shipped in PR 3803. The part 2 question at owner-decisions :25 is stale under the owner's 14:04 CST redirect.
  - Leftover F4: `lint/report_guard.py:314` and `:2340` cover `set_auto_merge`. But no report-guard test names it; only `enable_pr_auto_merge` at `lint/test_report_guard_landing.py:191`. This is a note, not a debt: there was no incident.
  - Leftover F5 (reword `tests/guard/s13406-merge.py:280-282`): unknown. Those lines moved in PR 3803.
- **D. Merge tool has no batch proof mode.** Close; settled by r42 (owner-decisions :168-169). The "OWNER'S CALL" line at facts :272 is stale; re-point it. Further batch work belongs to queue group 18 (combine train and tournament).

**2. Lanes**
- Lane `proof-live-head-green` (item A) and lane `draft-confirm-merged-tree` (item B) can run in parallel.
- They touch the same two files but different functions: `confirm` and preview for A, `draft_step` for B. The open-PR clash check should read a clean merge.
- Each lane runs a test-author (red first), then a builder, then one reviewer. A review is required because both change a merge check's verdict (rule `roles-solo-reviews-logic-diffs-only`).
- Nothing else is ordered after them. Items C and D are record edits only: a one-line note for F4, and close lines in the gripes and facts files. The consultant does those.

**3. Owner questions**
- None blocking. Decisions merge-practices M3 and `records-index-at-merge` answer both fixes.
- Optional, never blocking. Departs from: `records-index-at-merge.md:8` ("`--confirm` on a draft … never merges main"). Should `--confirm` on a draft simply run `--ready`'s path (`merge_main=True`)?
  - (a) Keep two paths with the merged-tree checks above. Recommended: no departure.
  - (b) Collapse onto `--ready`. One path, but it pushes a merge commit where today nothing is pushed.

**4. Drop or close**
- Item C: shipped (PR 3803), and the owner redirected part 2.
- Item D: settled by r42; a combined PR through `combine_train.py --build` is the batch route.
- The PR 959 bug stays excluded (owner is fixing it).

**5. Risks**
- Item A changes a merge check's verdict. Under the round-3 net-value test, a head that main refuses now merges. Its harm is about zero, because the live head's own green run proves the very tree that merges. The reviewer should confirm the fallback never fires on a red or unknown live head.
- Item A adds one GitHub read, only on the path that refuses today.
- Item B adds a second worktree and a merge-tree build per draft `--confirm` that lacks the tip. The cost is unmeasured; state it in the `draft_step` docstring.
- Lines in the debt and the gripe are stale. Briefs should cite symbols (`proven_head`, `draft_step`, `confirm`), not lines.
- `merge/test_merge.py` is 29,859 lines. Briefs name the fixtures (`rollup_reads`, `on`, `run_merge_once`) so agents read only those.

All reads were at origin/main 6ada05f809. Relevant files:
- /Users/shivinate/Developer/claude-settings/merge/merge.py
- /Users/shivinate/Developer/claude-settings/merge/test_merge.py
- /Users/shivinate/Developer/claude-settings/docs/decisions/merge-needs-current-base.md
- /Users/shivinate/Developer/claude-settings/docs/decisions/records-index-at-merge.md
- /Users/shivinate/Developer/claude-settings/docs/debts/draft-confirm-merged-tree.md