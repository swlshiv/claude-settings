# Plan: the merge tool finishes its ready and review steps

Status: design, not built. The build lands on top of PR 4771 (the enqueue lock: the merge lock held only while a queue enqueue runs; branch `enqueue-lock-2`).

Refuter: refuter opus, 2026-12-13, revise (run ae7e28b92ca6a18fa)

owner, 2026-12-13 14:52 CST: asks why the merge steps still run by hand. The aim is to mechanize them. This plan mechanizes three of them.

## The gap

After a review, the batch runner still does three things by hand:

1. It marks the draft PR ready. `Host.ready` (merge/merge_host.py) sends nothing and returns False, so the PR stays a draft.
2. It waits for the ready run, then runs `merge N --confirm`. The CI wake (hooks/ci_wake.py, `triggers`) watches a ready run only after a `gh pr ready` call. It watches the merge's own run only after `merge N --confirm` (`watch_merge`).
3. It posts the review log as a PR comment. `merge N --review-record` prints the log and posts nothing.

## Changes

1. **The CI wake watches the ready run.** It watches after `merge N --ready` as well as after `merge N --confirm`. The build adds `merge N --ready` to `triggers` (hooks/ci_wake.py) and to `ci_events` (hooks/stall_watch.py, the one recogniser of `merge --confirm`). `watch_merge` watches the ready run when the PR is open, not a draft, and its head runs are not settled. It then gives one verdict. A green verdict says to run `merge N --confirm`. A queue merge must not wake again on confirm (note `queue-merged-rewake-on-confirm`, a wake that fires again after a queue merge).
2. **`Host.ready` marks the PR ready on a computer.** It runs `gh pr ready N` locally, as `Host.to_draft` already does. In cloud (`CLAUDE_CODE_REMOTE` is `true`) it keeps the MCP route (`READY_ROUTES`, the cloud route text). A cloud session answers GraphQL with HTTP 403 (route `graphql-gh-api-cloud`, merge/merge.py, the read-path comment), so the refusal is cloud only and the local call stays allowed. It runs only when the step pushed no page commit. A page commit means the draft run of the new head has not shown yet. A ready mark then can cancel that run before it shows (skill `ci-hygiene`, the CI upkeep skill, step 11). The session marks ready after the run shows.
3. **`merge N --review-record --post` posts the review log.** It posts the log by REST as a PR comment. It skips the post when the head already has an identical log.

## Stays by hand

- The review.
- One `merge N --confirm` per wake-up. A hook that ran it would be auto-merge in effect.
- The wait for the draft run after a page push.
- A queue wait past the 120-second window. The wake then ends silent (note `queue-wake-window-ends-silent`, a wake that ends with no line).
- Cloud ready (debt `lane-ready-mark-mcp-cloud`, the cloud lane's ready mark). The cloud enqueue is built (`Host.cloud_enqueue`).

## Decisions

- `scan_ci_wait` (hooks/stall_watch.py) opens no fallback check-in for a ready mark the merge tool makes. Item 1 covers that run. A `gh pr ready` that a session runs itself still opens one.
- `draft_step` (merge/merge_ready_pass.py) reads no review log. So a ready mark the tool makes checks no review. This plan adds no guard. Debt `pr-ready-unguarded` (nothing guards a ready mark) holds the gap. The build adds this line to it.
- Debt `lane-ready-mark-mcp-cloud` is rewritten, not retired. Its local route is fixed. Its cloud route stays.

## Records to rewrite with the build

Rewrite each in place. Keep only what is true after the build.

- Decision `records-index-at-merge` (the page-only commits at merge): the sentence that says the tool's own ready mark is always refused (`Host.ready`). Also its three-step ready route.
- Skill `ci-hygiene`, steps 9 and 11 (skills/ci-hygiene/SKILL.md).
- hooks/guard_merge.py: the remedy texts `READY_MARK_REASON` (its "Remedy:" line), `READY_PUSH_REMEDY_PENDING` and `READY_PUSH_REMEDY_GREEN`.
- Note `ready-remedy-needs-second-hop` (the ready remedy names a second step): the second step applies only after a page push.
- The `--review-record` help text in merge/merge.py. It says the flag posts nothing.
- Decision `pr-review-record` (the review log's rules): the cost bullet for `--review-record` under "The cost".
- Debt `lane-ready-mark-mcp-cloud` (see Decisions).
- Debt `pr-ready-unguarded`: add the `draft_step` line.
- The module docstring of hooks/ci_wake.py (lines 1-4 and 35-37). It names only `gh pr ready` and `merge --confirm`.
- Note `queue-merged-rewake-on-confirm`: delete it once item 1 fixes it. Drop its line from "Open notes" in the trial-day runbook (docs/plans/merge-queue-trial-day.md).

## Cost

These costs are for the build's record. The build's test counts the reads.

- Item 1: one REST PR read per `--ready` run, plus the reads the watch already makes. No new process. No file.
- Item 3: one REST read for the identical-log check. One POST when the log is new.

## Order

Item 1 lands with item 2, or before it. Item 3 has no order.

## Not in scope

No auto-merge. No cloud change. The cloud path stays by hand (the trial-day runbook `docs/plans/merge-queue-trial-day.md`).
