# Pick: step:retire-run-after-ready-merge (guard-split step 2)

Question (guard-split, 21:44 CST Dec 5, 2026, word for word in substance):
What goes red: lint/check_debt_retire.py:206 requires the cited run's sha to be an ancestor of the PR head. A ready pass that merges main, or a page-only push, moves the head, so the old cite reads red (:210). The pass passes first (it judges the cite against the old head, merge/merge.py:815) and the red shows on the ready run.
Why a printed line cannot say the fix: the debt job runs only on pull_request events, with no `edited` type, and a dispatched run runs no debt check (checks.yml:6-7, :1047-1093). A new cite after the run needs a new push (check_debt_retire.py:266-268), and a ready PR takes no push. The debt `ready-merge-cite-refused` already holds this (Retire: none yet; its options a or c close it).
The line itself: after merge/merge.py:6712 when the head moved and the PR closes a debt and cites a slug; plus a keep entry in bin/verdict:23-34, a row in lint/test_verdict.py:2164-2185, and a DraftReady case near merge/test_merge.py:31841. Merge-tool program logic (test-author, builder, reviewer rounds).
(Map by an Explore agent on haiku; the lane did not re-read each line.)

Options:
(a) Build the line as picked earlier. Gain: the lane sees the stale cite at the pass, not on the ready run. Lose: a hint with no way to act on it; merge-tool logic and three files.
(b) Do not build it: add a sighting to debt `ready-merge-cite-refused` (PR 4381 cited a debt and merged main) and leave the fix to its option a or c. Gain: no new code. Lose: no earlier hint.
(c) Build the debt's option a or c. Largest; needs a slice and a refuter.

Prior pick: the Sim Manager picked (a), building the line (seven-guards pick, 18:02 Dec 5).
Session lean: (b), with the lane.

## Refuter result (a95b35f5e7f5ca005, opus, 21:46 CST)
REVISE: take (b), but correct the debt first. Wrong premise 1: the workflow also fires on `ready_for_review` (checks.yml:7); the debt job reads the body as it is now (checks.yml:1083-1110), so re-cite, set draft, mark ready again re-runs the debt check. Wrong premise 2: that is the fix; the debt's own remedy says "re-cite after --ready" (docs/debts/ready-merge-cite-refused.md:6). The cited run must be green on the new head; the ready run cannot be cited (its debt job is red); a dispatched run on the new head could serve. Untested: whether a second --ready merges main again. Holds: check_debt_retire.py:206-210; merge.py:805-816. Debt gap: CI passes the page-only head straight in (checks.yml:1100,1110); check_debt_retire.py strips no page-only commits (only merge tool head_under_claims does), so a page commit alone reds the old cite; the debt's option c would not close the CI case. Simpler route: no merge-tool code; rewrite the debt's remedy in place to the working path (cite a green run on the new head, draft, ready again), add the PR 4381 sighting, fix the "Where" line to name the page-only gap. The earlier hint, once the remedy is proven, belongs in DEBT_CITE text (merge.py:403), not three new files.

## Taken
(b) as revised by the refuter: the Sim Manager's pick, not an owner ruling (21:46 CST Dec 5).
