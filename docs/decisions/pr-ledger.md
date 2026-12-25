# Every open PR has one next act

## The question

Why did reviewed PRs sit idle, and what makes "passed review, then merged" hold?

## The ruling

Owner, 2026-11-07 12:22 CST, in chat to the coordinator. Quote:

> "the fact that PRs slipped everyone's radar itself despite us having them be part of our triage/status/plans/goals/handoffs means there's a mechanical failure here and you need to solve that"

Coordinator, 2026-11-07 12:33 CST: the proposal is accepted as written (the owner asked to solve it; it can be undone).

The intake rule:

- owner, 2026-12-21 20:36 CST: sessions reach out to the batch runner when it is active. The batch runner takes a ready PR that no session handed in only when the owner says so. That role is retired (ruling `own-eliminate-batch-runner`), and no role takes hand-ins now.
- A PR joins a batch only through its review record (owner ruling 113 a, waiting-page item 113 a, 2026-11-01 04:26 CST; decision `pr-review-record`).

Later coordinator rulings, Nov 7:

- Coordinator, 2026-11-07 13:20 CST: a gap gets fixed, not filed as a note.
- Coordinator, 2026-11-07 13:41 CST: part 3 is split. 3a is the ready-steps change on branch `ready-steps-next-act`: ready and stalled steps get one next act in `build.py`, plus a ready count. 3b comes after part 1 merges: `build.py` shows a PR's next act from `merge --reviewed --json`.
- Coordinator, 2026-11-07 13:53 CST: a draft with no record reads `lane round 1`. An integration PR labelled `batch` reads `batch run`.
- Coordinator, 2026-11-10 01:07 CST, replacing the 2026-11-07 13:54 CST line that had `merge --lane-lint <pr> --integration` set the `batch` label after a PASS: `merge --lane-lint` stays read-only, so the `batch` label write moves out of part 1. Part 4 builds it as its own write, with its target check. Not built here (PR #2845 leaves the label setter for part 4).
- Coordinator, 2026-11-07 14:40 CST: a lane whose status bucket is completed or failed is not live. Every other bucket stays live, `review_ready` included; an idle session status is live.
- Coordinator, 2026-11-07 15:10 CST: design times use the delivery time, 12:33 CST.
- Owner, 2026-11-10 14:07 CST, relayed by the coordinator at 14:08 CST: "i agree on letting it survive a clean merge where batch ci sees the problem rather than asecond review i agree it shd be mechanical tooo". The rule is in decision pr-review-record, The review a changed head owes.

## The evidence

Measured 2026-11-07 12:28 CST. "cs" is claude-settings. "q_max" is a second repo.

- 68 open cs PRs. 66 of them are drafts.
- 25 open q_max PRs.
- None of these PRs had landed.

Audit of 52 of them:

- 28 passed review and never reached a batch runner: 19 cs, 9 q_max.
- 15 never finished review.
- 6 wait on the owner.
- 3 are replaced or obsolete.

Failure points, each with its evidence:

- **F1. Lanes ended without the review record.** `merge --reviewed` at 12:27 CST found a review record on 3 of 67 open PRs: #919 (a review record for an old head), #1042 (lane `coordinator-acts`) and #1353 (a lane that waited on a forward). Six of eight sampled lanes sent PASS by message only: #1371, #1314, #1325, #1337, #1349 and #1363. #1371 has 0 comments. Nothing stops a lane from ending `review_ready` without its review record.
- **F2. The batch runner's queue was private.** It came from messages and lived only in batch runner 8's context (the runner's session label). Its heads went stale. #1371 was queued at commit 6086dc37 (the queued head). Its live head is commit 2d13d2bc. Its round 3 PASS covers the old head.
- **F3. A whole-queue hold had no age.** Waiting-page item 330 b (main red on a flaky test) held every merge from about 05:00 CST. PRs that change a guard or check went one per batch. No PR showed the hold.
- **F4. Trackers count presence as progress.** Decision `stalled-steps` counted an open PR as a live lane. `skills/roadmap/build.py` counted any non-archived session as live. After 3a, a completed or failed lane holds no step, and a `review_ready` lane still hides its draft from the over-12-hour draft row. Related: roadmap step `triage-stale-ready-report` and #1082 (roadmap build upkeep).
- **F5. Lanes cannot find the batch runner.** The `list_sessions` tags filter returns "not currently available". Hand-offs routed through the coordinator. #1353 waited on that forward.
- **F6. Stacked or dirty PRs have no next act.** #1042 has a done review record. It is stacked on #919 and dirty (it cannot merge cleanly). It sits in no queue.

## How it works

One ledger. Home: `merge/merge_pr_ledger.py`. It extends `merge --reviewed`, which stays in `merge/merge.py`. It adds no tool.

Each open PR gets exactly one next act. The tool reads it from GitHub alone. The first match wins:

- Done review log for the live head, with a lane-lint PASS at that head: `batch`. Without the PASS: `lane lint`, owner the lane (coordinator pick, 12:01 CST Nov 12). A PR whose lane lint was skipped because its CI is green reads `batch`. A clean merge of main keeps a record for the live head (decision pr-review-record, The review a changed head owes). Not built.
- Review record open: `lane round n`, n the next round owed: one past the top round of the record and the earlier ones, also after a failed fix verifier. With no round left (the final round is spent, or a fix verifier failed after a passed round 2, or after a failed round 2 whose fix check passed): `new pull request`, as record `hold-unsafe-after-round-3` sets it. (read merge/merge_pr_ledger.py::pr_next_act) (read merge/merge_review_log.py::review_next_round)
- Review log stale, newest record has no Fix check line: fix verifier.
- Review log stale, newest record has a PASS Fix check, and the live head is a conflicted merge of main into the fixed head: one more fix verifier (decision pr-review-record). Its prior record must be a PASS that `review_state` accepts. Not built.
- Review log stale, and its fix verifier failed after a passed round 2, or after a failed round 2 whose fix check passed: `new pull request`. (read merge/merge_pr_ledger.py::pr_next_act) (read merge/merge_review_log.py::failed_after_pass)
- Review log stale, in any other case: the fresh full review at the live head, as decision pr-review-record (The review a changed head owes) sets it.
- Label `held`, `parked` or `replaced`, with a `Waits on: debt:<slug>` or `Waits on: page:<item id>` comment line: `waits on` that debt or item. With no valid `Waits on:` line, the label holds nothing: no next act, shown red, even on a draft (lane pick, 12:13 CST Nov 12). This check runs after the stacked rule.
- Label `batch` on an integration PR: `batch run`. It has no age limit and is never red by age (owner, 19:26 CST Dec 24, 2026, card 1359 option A, ruling `own-delete-dead-batch-warning`: no code sets the label). Its age counts from the label's last `labeled` event. An integration PR still forms when the situation calls for one (decision `session-tiers`, the owner's 10:23 CST Nov 20 ruling).
- The PR's base ref names an open PR's head branch (#N): blocked on #N. A `Based on #N` body line does not stack (coordinator pick, 12:01 CST Nov 12, from review round 1).
- Draft with no record: `lane round 1`.
- None of these: no next act, shown red.

The first match wins, in this order. A held or unparseable record matches no record rule, so it falls to the label, blocked and draft rules. A stacked PR with a done record reads `batch`; the merge refuses one that cannot merge cleanly.

The ledger reads no pull request's CI state. A batch line is a done record for the live head. `merge --lane-lint` checks the join. A PR's own run checks the merge, and a batch's integration PR run checks the batch. Its CI-side reads are main's runs, judged per workflow, for the main-red hold.

Only the act `batch` has an age limit, in one constant, `PR_STATE_AGE_HOURS` in merge/merge_pr_ledger.py. It is 24 h, an unmeasured first guess at one batch cycle (coordinator pick A, 12:33 CST Nov 7). Every other act has no limit: batch run, lane round 1 to 4, fix verifier, fresh full review, lane lint, `waits on` and blocked on #N. Owner pick a on item 572 (ruling `own-572-a-ledger-by-age-only`, 23:10 CST Nov 15) retired the 72 h numbers of the lane acts: a stalled review is flagged only by an age measured from the review records. Step `pr-ledger-round-ages` holds that measure. A hold still goes red when it has no page item or debt, and blocked on #N is red while #N is red. A batch act over its limit is red.

A main-red hold shows on each batch line it holds.

The tool prints two numbers. Each one's target is 0:

- Longest wait from a done review record to now. It counts the acts `batch` and `lane lint`.
- Count of open PRs with no next act.

### Type labels

Owner, K18 and L3 on Sim Manager's sheet, 2026-11-25 16:01 CST, after the Nov 24 17:55, 18:50 and 19:03 CST rulings: a PR carries type labels, set by the merge tool at one sync.

- The sync runs at `merge --ready` and `merge --confirm` (`sync_type_labels` in `merge/merge_audit_prs.py`). It is diff only: it adds the type labels the PR's changed paths call for and removes the stale ones, and writes nothing when they match. The types are recomputed from the paths on each run. A label is created on first use.
- The types (`pr_types`, `TYPE_LABELS`; session pick): `type:docs` for a path `is_doc` reads as a doc, `type:screens` for a path with a suffix in `SCREEN_SUFFIXES` (`lint/ui_suffixes.py`, also read by `lint/compliance_probes.py`), `type:plumbing` for any other path. A PR may carry several. A rename counts its new path only.
- The sync touches no label but these three. The hold and batch labels above, and any other label, are never added or removed by it.
- A refused or failed read or write prints one `UNKNOWN` line and the ready mark or the merge goes on.
- `merge --audit-prs --labels` is the dry run: one line per PR in any state, with the types of its diff from git (`base.sha...head.sha`), no label written. A closed PR that was not merged reads `replaced by #N` only when a `REPLACED_MARKER` pointer comment names it, else `no ruling`.

Not built: any label on a PR outside the two runs above and the backfill below. Each waits on the owner (questions on Sim Manager's sheet). The status labels are built; see `### Status labels`.

Backfill done, once (owner, 10:36 CST Nov 30, 2026, type labels only). At 00:30 CST Dec 2, 4 of 73 open PRs already had a type label. At 00:44 CST Dec 2, a one-off script added type labels to 68 open PRs, so 72 of 74 open PRs then had one. The list came from the dry run `merge --audit-prs --labels`, and the script called `pr_types` and `Host.add_labels`. PR 4123 was skipped: the one-off script's Windows cp1252 decode failed on its file. The skip was the script's, not the tool's. At 01:52 CST Dec 2, PR 4123 was labelled type:plumbing: 72 of 73 open PRs then had one (open PRs closed in between). The backfill labelled 69 PRs in all: 68 at 00:44 CST and PR 4123 at 01:52 CST.

Readers:

- Triage, at each roadmap publish, from part 3b. `skills/roadmap/build.py` prints a `stalled pr:` line for each red PR. The line is red, like a stalled step. From part 4, the Stop hook in `lint/report_guard.py` holds triage until each line is disposed. Triage disposes a `stalled pr:` line the way it disposes a stalled step (decision `stalled-steps`): it gives the PR a next act, or names it under Input Needed, which escalates it to the coordinator.
- Coordinator reports carry the two numbers.
- Lane side, part 2: `lint/report_guard.py` refuses a lane's final report that claims a round PASS with no review record for the live head.

Build order. Part 3b starts only after part 1 merges. This record sets no other order.

1. The ledger in `merge/merge_pr_ledger.py`. Lane `pr-state-is-on-the-pr` builds it. Its labels cover held, parked, replaced and batch. Its sweep is this ledger read.
2. The lane check in `lint/report_guard.py`.
3a. Ready and stalled steps get one next act in `skills/roadmap/build.py`, plus a ready count. Branch `ready-steps-next-act`.
3b. After part 1 merges: `merge/merge.py` adds `--reviewed --json` and makes the stale-record act match this record. A held record on an old head falls through to the label rules, as above; part 1 tests stale first, so 3b fixes that order. The publisher runs it inside the read it already makes and passes the result in the live file. `skills/roadmap/build.py` shows each PR's next act and prints the `stalled pr:` line; it starts no process.
4. `lint/report_guard.py` checks the report's `Unstarted:` line against the ready list, the on-merge Deviations line, and the parser gaps on PR #1503. It also holds triage until each `stalled pr:` line is disposed, as it does for `stalled step:` lines. Per the 13:20 ruling, those gaps are fixed here, not filed as notes.

### Status labels

Rulings:

- Owner, 12:11 CST Nov 29, 2026: asked for the words superseded, wrapped, stale, unknown and dead-end on closed and idle pull requests. No `status:stale` label exists.
- Owner, 12:20 CST Nov 29, "approved" (b): old open drafts are labelled held or parked. The idle label is gone (question 36, below). Owner, 14:21 CST Dec 2, 2026, question 38, relayed by Sim Manager, picks option 38a: the red ends together with the time-based label. His words: "approved for now -- with a note that we'll get to these again evnetually". This joins the question 36 answer (08:52 CST Dec 2, 2026: "i wouldn't want to label prs from a time measurement"). A draft with no hold label and no `Waits on:` line shows no red and no label; it is just an open draft. A hand-set `held`, `parked` or `replaced` label is unchanged: with no valid `Waits on:` line it still reads red, under the existing hold rule (see How it works). The ruling does not reach it. It ruled on a draft that "shows no red and no label", and a hand-set label is a label. This is Sim Manager's pick (a), 16:06 CST Dec 2, 2026. The ruling holds for now; the owner will revisit it.
- Owner, 19:03 CST Nov 24: labels are created on first use, with no per-repo setup.
- Owner, 08:52 CST Dec 2, 2026, question 36: "i wouldn't want to label prs from a time measurement". No status label comes from an idle time. A hand-set `parked` is kept.
- Owner, 08:52 CST Dec 2, 2026, question 37: "it would leave them unknown for now, there are probably more important things that should be in your queue". The sweep gives the pull requests closed before Nov 14 no row, so they stay `status:unknown`. The write gate stays False.
- Labels only, never a close. The sweep closes no pull request.

What is built (`merge/merge_audit_prs.py`; `STATUS_LABELS` and the pointer forms are in `merge/merge.py`):

- `STATUS_LABELS` names four labels: `status:wrapped`, `status:superseded`, `status:dead-end`, `status:unknown`. None is a hold label, so none holds a pull request.
- `pr_status` is the one rule. It is pure: it reads no file and makes no call.
  - Merged: no status label.
  - Closed and not merged: the status of the newest pointer line, else `status:unknown`. `Replaced by #m` gives superseded, `Merged in #n` gives wrapped, `Dead end: <note>` gives dead-end. The `REPLACED_MARKER` form still counts. A hold label it carries is kept and judged.
  - Open: any `status:*` label is removed.
  - Open draft with a `Waits on:` line: no hold label changes.
  - Open draft with no `Waits on:` line: no label and no JUDGE. It stays on the audit list as `none (draft, no Waits on: line)`. No idle time is read.
  - Open and ready: no status label.
  - `held`, `parked` and `replaced` are never removed.
- The sweep is `merge --audit-prs --labels --status [--since DATE] [--write]`. Without `--write` it is a dry run (GitHub GETs only, no label write, no git process): one row per pull request inside the date floor, `#n STATE; status: <label|none> (why); waits: <item|none>`, plus `; JUDGE:` where a person must read it. With `--write`, it posts one write per pull request whose added labels change and one delete per removed label. It writes nothing when nothing differs. A failed write prints `UNKNOWN` on its row, and the sweep goes on. It touches no type, batch, held, parked or replaced label, and it writes only status labels.
- The date floor is `STATUS_SINCE` (the value of `REPLACED_SINCE`) unless `--status --since` gives a UTC time or a day. A pull request with every time before the floor gets no row. `--review-tally --since` takes a UTC time only.
- The floor limits the pointer read only. A `Waits on:` line is read whatever its date, for every open draft with a row.
- The write gate is `STATUS_WRITE_OPEN = False` in `merge/merge_audit_prs.py`, read at call time. While it is False, `--write` is refused: a non-zero exit, no POST or DELETE. The refusal names owner question 37 (the PRs closed before Nov 14) as answered at 08:52 CST Dec 2, and says that answer keeps the gate closed.

Owner questions 36 and 37, answered 08:52 CST Dec 2, 2026:

- Question 36: no label comes from an idle time. The idle threshold and its head-age read are gone from `merge/merge.py`.
- Question 37: the pull requests closed before Nov 14 get no row and stay `status:unknown`. The gate above stays False.
- `merge/merge_audit_prs.py: REPLACED_SINCE = "2026-11-14T04:01:58Z"`. `STATUS_SINCE`, the status sweep's default floor, takes this value.
- No label is written live while the gate is False. The build's tests write only to fakes.

Cost (the docstring of `audit_status_labels`; the `Waits on:` read was measured once, at 05:12 CST Dec 2, 2026, from the oldest open draft's creation on Nov 12: 53 pages, 5293 comments, 34 s, cheaper than one read per open draft at about 70 calls; the pointer read is unmeasured): one `GET pulls?state=all` per 100 pull requests; one `GET pulls/N` for each closed row whose list row has no `merged_at`; one read of the repo's comments per page since the floor (the pointers); a second read of the repo's comments per page since the oldest open draft with a row was created, only when that is before the floor (the `Waits on:` lines: every comment page of the repo since that date, so its cost grows with the oldest draft's age, not with the draft count; a read past the page ceiling is a Stop); and, with `--write`, one write per changed label call, none when nothing changes. No git process, timer or file. It runs on demand.

Test line: `PrStatusRule` (`merge/test_merge_audit_prs.py`) covers each branch of `pr_status`. `AuditStatusLabels` covers the dry-run row format, the JUDGE rows, no write without `--write`, and the `--since` floor. `StatusLabelSync` covers `--write`: it changes only what differs, and never touches `parked`. `StatusWriteHeld` covers the refusal: no write, and it names question 37 as answered at 08:52 CST Dec 2, never as waiting. It names no question 36, no sheet line, no pull request and no branch. In `merge/test_pr_ledger.py`, `test_a_status_label_never_holds_a_pull_request` guards that no status label holds a pull request. The parked-red rule is covered by the existing `test_a_held_draft_with_no_waits_line_reads_red`.

Known gap: a closed pull request whose only pointer predates the date floor reads `status:unknown`. A run with an earlier `--status --since` reads it.

## The cost

Per rule `outcomes-mechanize-rules`:

- Process starts: one `gh api` call per read, and git starts for the checkout, a fetch of main, and reads of the config and main's workflow files (`git ls-tree` and `git show`). The git count grows with the number of workflow files and is not measured. Files written: none. Timers: none. Logs: none.
- How often: at each `merge --reviewed` call. From part 3b, at each roadmap publish. At each lane Stop, the lane check (part 2).
- Reads per `merge --reviewed` run, all from GitHub:
  - the open-PR list, and the repo's comments since the oldest open PR (one list each);
  - one `issues/<n>/events` list for each PR that reaches the hold rule with the `batch` label, or with a hold label and a valid `Waits on:` line;
  - when a batch line exists, one page (50) of main's runs. A run's jobs are read only when that run did not succeed, plus, for each candidate run it examines, its jobs and, unless the red already stands, its workflow file.
  - for each open PR whose newest record is stale, the clean-merge survival check's reads (decision pr-review-record, the cost): one `gh` commit read per commit walked, plus one compare per merge commit, local `git` starts, and at most one `git fetch origin` a run. The merge-tree writes objects to the object store.
  - Measured once, 2026-11-18 08:25 CST (14:25 UTC), with `merge --reviewed --json` over this repo's 469 open PRs (247 read RED), from the Host's `route_counts`: 184 `gh` calls in all. `GET pulls` 5; comments 85 (`GET issues/comments` 84, `GET issues/{n}/comments` 1); `head_state` and `rollup_green` 9 (`gh run list` 3, `GET commits/{sha}/check-runs` 3, `GET commits/{sha}/status` 3: the two rollup reads share the check-run and status calls through the memo, so they are one count); `GET issues/{n}/events` 0 (no open PR was labelled `batch` or held); survival walk 85 (`GET commits/{sha}` 62, `GET compare/{sha}...main` 23). One run, one repo, one time of day: it bounds the cost, it does not average it. `--json` adds no call to a `--reviewed` run.
- The type label sync (`merge --ready`, `merge --confirm`): the PR's labels come from the PR object the run already holds (`Host.info`), so they cost no read. Its one read is the PR's changed paths: one `GET pulls/<n>/files` call per 100 files, once a run. Writes only on change: one `POST issues/<n>/labels` for all adds, one `DELETE` for each stale label; a PR whose labels already match costs no write. No file, timer or process of its own. A write clears the host's GET memo, so the sync runs after a run's last memoised read.
- `merge --audit-prs --labels`: GitHub GETs only, no label write. The git fetches write refs and objects in the clone; the work tree is unchanged. One `GET pulls?state=all` call per 100 PRs, one `GET issues/comments` call per page of comments since 2026-11-14T04:01:58Z (only when a closed PR is unmerged), one `git fetch` of the pull heads, one `git fetch` for each base or head commit the clone lacks, and one `git diff` per PR. A list row that carries no `merged_at` costs one `GET pulls/<n>`; GitHub's rows always carry it. The reads are bulk reads, so a budget under a tenth stops the run. No per-PR `pulls/<n>/files` call.
- Reads per lane Stop (part 2): none unless the final report claims a round PASS. Then two `gh api` reads per claimed PR: the PR's head and its comments. A stale newest record adds the survival check's reads, the same as above.
- Tests to write with the build, one per red: no review record; stale head; batch over its limit; hold with no item.

## Open

- Batch runner 8 activity from 2026-11-06 15:15 CST to 2026-11-07 05:00 CST: unknown.
- The q_max PRs were not sampled.
- A `review_ready` lane stays live (14:40 ruling), so its draft hides from the draft row. Unknown whether part 3b's `stalled pr:` line covers it.
- Dated by: a change to how the queue is read, or to the next-act read in `merge --reviewed`. Either change rewrites this record.

Kind: build
Plan: docs/decisions/pr-ledger.md#the-ruling (all)
Plan: docs/decisions/pr-ledger.md#how-it-works (all)
Home: merge/merge_pr_ledger.py
Home: merge/merge.py
Home: merge/merge_audit_prs.py
Home: lint/report_guard.py
Home: skills/roadmap/build.py
