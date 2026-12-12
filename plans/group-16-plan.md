PARTIAL: group 16 is planned, but its two biggest builds wait on owner question Q1 and on group 17. Several of the queue's premises fail. Code was read at origin/main 6ada05f809 and step files at origin/roadmap eb57c56f5b. Nothing was written.

**Premises** (source kind, then verdict)
- P1 (queue) "`pr_waits_item` :6922": fails. It is at `merge/merge.py:6863`, the regex at :6854, `pr_event_label` at :6879.
- P2 (queue) "#3319 is brief-from-step part 2": fails. #3319 is step-done-check-field (3 files, conflicts with main). Part 2 is #3262, closed on 11-19 by the age sweep, not a verdict (`plans/stale-drafts-2026-11-19.md`). Its branch is still at 0492e30b5e: 19 files, 1471 lines. `docs/decisions/lane-brief-from-step.md:24` still names it.
- P3 (facts) "tiny-fixes-b never reached session-tiers": mostly fails. `session-tiers.md:162,175` carry it. What is left: :163 ("coordinator runs no merge") contradicts :175, and :188 points at closed #3465.
- P4 (queue) "extend the existing typed hold": the code holds (`merge.py:6851-6870`), but nothing uses it. The repo has 12 labels and none is held, parked or replaced. 0 of 68 open PRs carry any label (REST). Both incidents were outside a `Waits on:` line: the handoff hold, and #2889's step note (source of step hold-cites-live-item).
- P5 (refuter) "a handoff rechecks premises at load": holds (`hooks/precompact_handoff.py:795` `premise_note`).
- P6 (facts) "ready-no-queue-wait probably done": holds. `session-tiers.md:147`, commit b0fd168070 ("Drop the queue gate on the batch runner's ready mark").
- P7 (step) "queue-score-plus-agent is PR 2828": fails. #2828 is "Each plan ruling part cites its step". Its blocker, upkeep-keys-live-status, reads doing on closed #2878, while `skills/roadmap/build.py:42-46` already flags doing steps with no live lane. Whether the blocker is met: unknown.
- P8 (step) "backlog-drain ends when `roadmap/backlog/lost-prs.json` has 0 unsorted rows": fails. The file is on neither branch. Open PRs are now 68 (55 drafts, 48 untouched before 11-20), down from 356.
- P9 (facts) "#3415 heartbeat not on main": holds. `lint/check_debt_retire.py:128-145` is silent until its 1800 s cap. The PR conflicts with main (`merge-tree` exit 1).
- P10 (step) "59 fixed sleeps": stale. Finder at 6ada05f809: 9 sleep, 25 elapsed-assert, 466 wait-cap. The done check still fails.
- P11 (queue) "G4 and G5 need specs": holds. No source text exists in the repo, gripes or facts files.
- P12 (owner 17:55) "build only if it lands well": whether the narrowed design "landed well" was Sim Manager's call, not the owner's. Unknown.

**1. Items** (still real on main, fix, files, red test, failure class)
- A. hold-cites-live-item. Real: `merge.py:6863-6870` returns the item and never checks it. Defect.
  - Fix: one liveness read with three states: open, ended-or-not-found, unreadable. Ended gives act `none`, red, owner triage. Unreadable keeps `waits on`, marked "not checked", and never reads as ended.
  - A debt is ended only when its file is absent on main and at the PR head, because a PR may add its own debt (`docs/debts/README.md:30`).
  - A page item is looked up by key, as `page:` carries it (`merge/test_pr_ledger.py:286`), in the waiting copy. Move `waiting_copy` (`hooks/feedback_guard.py:416-420`) into `lint/layout.py` as its one home.
  - Files: merge.py, layout.py, feedback_guard.py, `pr-ledger.md:66` and its cost section.
  - Red test: beside `test_pr_ledger.py:284-290`. Gone debt goes red, closed item goes red, unreadable copy stays not red, live debt still waits as control (P2, P7, P11).
- B. `pr:N` and `main-green` kinds. No incident on a PR hold. A new feature: build only on Q1=C.
- C. #3335 "Ends:" line. Close it wontfix, under the owner's 17:55 fallback. Set step hold-names-its-end to a closed status and delete `docs/notes/ends-field-3335-handed.md`.
- D. brief-from-step part 2 (the `brief_rulings` check). Real: not on main. Defect, since it is ruled (owner 13:37 Nov 13).
  - Rebuild it on main from #3262: the check and its tests only, not the stale stack on #3206.
  - Red test: the three probes in `lane-brief-from-step.md:31-35`. A dropped close-after-replacer ruling must flag; a clean brief reads ok (P11).
- E. #3415 heartbeat. Real. Defect.
  - Fix: rebase the PR, keeping `_nowindow.run` (`check_debt_retire.py:137`).
  - The PR also swaps `communicate()` for `wait()` on timeout. That changes behaviour, and the reviewer judges it.
  - Red test: the PR's Heartbeat h1-h4 cases, red on old code (P2).
- F. tiny-fixes-b. Stale record to re-point: rewrite `session-tiers.md:163` and `:188` in place.
- G. convert-time-pinned-tests. Real. The done check fails.
  - Elapsed-asserts are in `lint/test_guard_log_report.py` (9), `test_wait_until.py` (7), `test_wait_pid.py` (5) and three hooks tests. Sleeps are in 7 files, including `tests/guard/s25798-page-item-design.py:352`, which is #2933 in group 19.
  - Converting a test loosens it: one mutant per case (P9).
- H. Idle minutes and the `Unstarted:` check. Partly built (`lint/report_guard.py:416-417`, `:1217-1229`). The rest belongs to group 1 lane 6.
- I. queue-score-plus-agent. Real: no score in build.py. Its trigger "each batch merge" may be stale now that PRs merge alone (`session-tiers.md:162`).

**2. Lanes**
- Can start now, in parallel:
  - L1, records PR on main (F, plus the stale cite at `lane-brief-from-step.md:24`, plus the note delete in C). It touches ruling text, so it gets one reviewer.
  - L3: E.
  - L6: D, test-author then builder.
  - L7: G, split by file, test-author only.
- L2, roadmap-branch writes: ready-no-queue-wait to done; tiny-fixes-b to done after L1; re-point backlog-drain's done check to `merge --reviewed` "open PRs with no next act: 0"; brief-from-step's pr to the rebuild. Also close #3335 and #3319. Do it under group 1's triage lock, or have triage do it now.
- L4: A. Runs after group 17's label lane, because it edits the same `merge.py:6851-6895` region, and only after Q1. It changes a check's verdict, so it gets the full review.
- L5: B, after L4, only on Q1=C.
- I runs after group 1 lanes 3-4 (triage).
- Merges follow M3 (clean merge with the base tip, green run) and M6 (a fix check on a finding's own diff). Notes follow M7 (each note its own file).

**3. Owner questions**
- Q1. The typed-hold route has no users today, and neither incident would have hit it. What gets built?
  - A: the liveness check only (item A), after group 17 writes labels. **Recommended.**
  - B: nothing; drop stale holds per your 17:55 fallback.
  - C: A plus the `pr:N` and `main-green` kinds.
- Q2. G4 (reviewer checklist) and G5 (suite scope) have no source text. G5 may be the same as folded step brief-runs-touched-suite-whole.
  - A: drop both until someone finds the tile-windows feedback text. **Recommended.**
  - B: the consultant measures round-1 FAIL reasons first, then writes specs.

**4. Drop or close**
- #3335: owner fallback.
- #3319 and step step-done-check-field: 0 steps carry `done_check` or `ci_only`, so the check has no incident.
- ready-no-queue-wait: done by b0fd168070.
- H: moves to group 1 lane 6.
- `s25798:352`: assign to one group, G here or group 19, not both.
- Step hold-names-its-ruling: keep it as a "later" candidate.

**5. Risks**
- L4 and group 17 edit the same lines; if they run together they conflict.
- The waiting copy can be stale (group 1 lane 5). A stale copy keeps a hold alive longer, which is the safe direction. An item swept from the copy after it closes, or never posted, reads as ended, which is intended.
- The glossary's status list (`GLOSSARY.md:99`) has no `dropped`, so L2 must pick a status the roadmap build knows.
- L3 can break Windows if a rebased Popen loop skips `_nowindow`.
- The heartbeat tests patch the interval small, which makes them timed tests (P5).
- D costs one model call per brief (`lane-brief-from-step.md:47`).

No Monitor or background task was started.