# Ready-mark head read (question 34): refuter verdict, word for word (refuter, returned 20:32 CST Dec 2, 2026): REVISE

**Verdict: revise.** 34d (read the head once) is the right core, and every code premise holds. But the plan settles the budget numbers without grounds. Its (d+) option opens a new hole. Its red-test list for (d) is short.

**Extra parts:** none. The file holds only the brief and the plan.

**Premises** (origin/main 38a2326bf2)
- P1 holds. The second read and both allow branches are at `hooks/guard_merge.py:2843-2854`.
- P2 holds. Case 2b is at `tests/guard/s43727-ready-hook-budget.py:171-184`.
- P3 holds. `ready_page_state` reads the head first (`merge/merge.py:6303`), and nothing hands that head to the mark rule.
- P4 holds as the plan marks it: the "50 s stays as a ceiling" claim fails.
- P5 holds. The owner picked the 60 s on Oct 14 (`guard-hooks-fail-closed:10`). It has no row in `hooks/limits.json`.
- P6 holds. Commit 98bf98ef3c (Nov 21, first version of the mark rule) added the allow and its reason. Commit 4fd8e16c75 (Nov 22, the shared 50 s budget) fixed a 70 s run against the 60 s kill, and that fix made 2b possible.
- P7 and P8 hold. A killed hook lets the call through, and `docs/map/` has no entry for either ready rule.
- **"Settled: the 10:27 ruling bars 50/40/10/20" fails.** Decision `outsider-fixed-numbers` says step one "deletes and moves no existing number" and "Copies stand until then". Its "Not decided here" list has two items that apply:
  - "Safety margins under an outsider number". The 10 s gap that makes 50 is one.
  - "Hook timeouts and CI job caps. They wait on decision `hang-stop`" (the CI and lint hang stop).

  So the budget is an open question with a home. The owner's words do not settle it. The (d+) row for the 60 s also departs from that record, and the plan's Departs-from line leaves this out.
- Small: the line numbers are off by one. The 40 s is at :478, the 10 s at :479, the 50 s at :480 and `_READY_START` at :481. Debt `ready-unread-head-allows-pass` cites :478 and :480.

**Gaps**
1. **(d+) deletes :2791 and opens a hole.** That line is the only time stop on the agent-file scan (`if ready_budget_left() <= READY_MARK_READ_TIMEOUT: break`). Without it, the scan is bounded only by bytes per file times the number of agents. After a 40–50 s page read it can run into the 60 s kill, and the kill lets the call through. That is the same hole commit 4fd8e16c75 closed. Lower the reserve to a stop at the budget's end; do not delete the break. Nuance 5 ("the reserve only refuses a valid agent pass") is half true: the reserve also keeps the scan inside the kill.
2. **The red tests for (d) are incomplete.** Case 1 and its control (`s43727:117-142`) assert that a head read runs (`head_grants`), so both break under plain (d), not only under (d+). The plan counts "case 1 changes" as a cost of (d+) only, which makes (d)'s "smallest diff" look smaller than it is.
3. **The head handoff must work on the "skip" path too.** `ready_page_state` returns "skip" after `host.pr` in three cases: a base that is not the default branch, a Record-claim head, and a head that lacks the base tip. If "skip" hands no head over, then "refuse when no page head was kept" refuses every mark on a dev-base PR. That flips the dry-merge and unchecked cases in `tests/guard/s43724-ready-mcp-mark.py`. Add a control case for a dev-base head.
4. **The handoff is left unsettled. Settle it on the route with fewer files.** Set `self.head` in `Host.pr`: one line beside `self.base` and `self.branch` (`merge.py:1558-1563`), with the Host kept per (selector, repo) in `guard_merge`. This keeps `ready_page_state`'s return contract and its tests in `merge/test_merge.py` as they are. A tuple return rewrites them.
5. Small:
   - The plan lists (a) as settled by the owner's 09:17 words, yet still offers it as an option. Either drop it, or mark it "shown for completeness".
   - The brief asked about decisions `draft-until-reviewed` and `pr-review-record`. The plan is silent on both. My read: they govern who marks a PR ready and when, not the head read, so the acts do not change.

**Simpler route:** ask (d) against (b) only. Leave out (a) on the 09:17 words. Move the budget numbers to a one-line pointer: they wait on step two of `outsider-fixed-numbers` and on `hang-stop`, which already park them. This gives up the owner picking the budget now. It removes the (d+) row and the departure the plan does not name, and it keeps this PR to one guard verdict.

**Revised acts:** use (d) with the handoff on every `ready_page_state` return path. The test author rewrites 2b, case 1 and its control, and adds the no-second-read case and the dev-base control. Keep the scan's stop. Do not file the budget row under this question.

Files: `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\ready-head-read-plan.md`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\tests\guard\s43727-ready-hook-budget.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\outsider-fixed-numbers.md`
