Decision: yes. Skip superseded push runs on main using GitHub's own concurrency group: one run going plus the newest run waiting, and a newer run replaces the waiting one. Do not use every-other runs or a cap of N. The cancelled runs reading UNKNOWN can be fixed in `judge`. The stable mover needs no change.

Premises (from the brief, checked against REST and origin/main):
- P1, brief: "13 push runs queued back to 06:17 CST". Fails. REST shows 12 queued, the oldest from 08:36 CST, and 9 more push runs in progress at once, the oldest from 05:54 CST.
- P2, brief: "46 runs queued". Fails. REST reports 30 queued; waiting, pending and requested are all 0. Eight PR runs have been stuck in the queue since Nov 11. Cancelling them is a batch-runner act.
- P3, brief: a cancelled run reads UNKNOWN. Holds. See `clear_rule.py:383` and `:472-474`, and `no-merge-onto-red-main.md:30`.
- P4, brief, rule `roles-each-layer-proves-once`: main's run skips a tree a passing PR run already proved. True in the code, but it never happens: 25 of the last 25 push runs had scope=success, so the skip fired 0 times. Main moves under each PR before it merges. This is a second cause of the backlog.
- P5, brief, `test-strategy-reset.md:28` ("Push and manual runs finish") and `checks.yml:22-24`: both hold today. Both stop being true under this plan, so they need the owner's grant under the stale-decision protocol.

The mechanism: change `checks.yml:25-27` so push events share one fixed group, for example `checks-push-main`. Keep `cancel-in-progress: false` and do not add `queue: max`, which turns replacement off. Pull request, schedule and dispatch runs stay as they are. This is the owner's "only x can be queued" idea with x=1. It only acts when a backlog exists, and it always keeps the newest commit.
- Every-other runs can skip the newest commit, and they skip even when runners are idle.
- The repo's skip-to-success pattern (the push and daily skip jobs) does not fit here. Its deciding job needs a runner, and a green run with nothing in it would move stable onto an untested commit.
- Saving: bursts alone would have dropped at least 5 of the last 15 runs (11:48/49/50Z and 11:12/15/16/20Z). With today's 4-5 hour lag, push load drops from 9 runs at once to 1. The exact number is unmeasured.

Code and record changes:
- `actions/ci-alarm/clear_rule.py:414-421` (the loop that picks the newest run per group): step over a superseded run the same way an empty run is stepped over. Superseded means all three: cancelled, no job started, and a newer run of the same file and group on the page in any status. This matches `no-merge-onto-red-main.md:71`, where a newer run still going "waits its turn". A human cancel with no newer run, or a cancel after jobs started, stays UNKNOWN. Rewrite the docstring at `:383` ("never swapped for an older run").
- `merge/merge.py:372-373`: base_state must never suggest "rerun" (`RERUN_REMEDY`) for a superseded run.
- Stable mover: no change. `stable.yml`'s `if:` only passes success runs, and `actions/stable-mover/run.sh:14-17` refuses anything else. Stable fast-forwards from one green head to the next.
- Records: rewrite `no-merge-onto-red-main.md:27-32` (the UNKNOWN list), `test-strategy-reset.md:28` and `checks.yml:22-24`. Departs from: `test-strategy-reset` "Push and manual runs finish". This waits for the owner's grant.

What proves each commit: the PR run proves a commit's own change, but on the older main it was tested against, not the merged tree. The newest push run proves the combined tree. That second proof is the check after merge that M3 names (merge-practices; owner ruling `own-merge-on-lint-pass`).

Red tests, in `actions/ci-alarm/test_clear_rule.py` beside `:470` and `:539` (test-practices P2 through `bin/red-run`, P3, P4; merge-practices M2):
- A page of [C3 cancelled with no jobs, C2 cancelled with no jobs, C1 green] plus C4 in progress reads green on the new code and unknown on the old.
- Controls: a cancel with no newer run reads unknown; a cancel after jobs started reads unknown; a superseded run over an older red reads red.

Risks:
- This turns an UNKNOWN refusal into an allow, so it changes a guard's verdict and needs review rounds.
- Blame becomes a range of commits. `breaking_run` already steps over cancels (`:354`), and `blames()` needs a re-run, so a red main means bisecting the skipped commits with manual runs before `git-red-main-reverts` can act.
- The daily runs everything after any push run (`nightly-skip.py`). That is the safe direction.

More runners: unknown until measured. This change frees the slots that 8 push runs take now. Re-measure the PR queue after it lands before buying more. The plan's concurrent-job cap was not read.

Deviation: I could not ask a blind agent, because I cannot spawn agents. The parent session's refuter covers that step.

Sources:
- https://github.blog/changelog/2026-05-07-github-actions-concurrency-groups-now-allow-larger-queues
- https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency
- https://docs.trunk.io/merge-queue/concepts-and-optimizations/batching
- https://docs.mergify.com/merge-queue/batches

Next: the deeper fix for P4 is a merge queue, so the tree a PR run tests equals main's tree and the existing push skip fires. That is a separate lane.