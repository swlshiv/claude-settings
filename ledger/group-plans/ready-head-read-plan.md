# Ready-mark head read (question 34): brief and plan (brief written 20:16 CST Dec 2, 2026)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; `git fetch -q origin main`, then `git show origin/main:<path>`). Read docs/map/ first.

Outcome: a pull request is never marked ready on a head that nobody could read, and the owner gets a question on it that holds every nuance already on record, not three thin options.

The owner's words (20:14 CST Dec 2, 2026), on my question 34 with options 34d, 34a, 34b: "34 i feel like had more nuance either within ur transcript of this session here discussed w me, or in the existing record itself bc the choices seem too simple — send a plan/refute on this."

The question as asked: the ready-mark guard reads the PR head a second time (hooks/guard_merge.py about :2842-2854) and allows the mark when that read fails; case 2b of tests/guard/s43727-ready-hook-budget.py pins that. 34d: reuse the head the page rule already read (merge/merge.py about :6282; hooks/guard.py about :3211-3217 and :3868-3870), delete the second read and both allow branches; this flips case 2b, rewrites decision ready-mcp-mark-guard line 15, and retires debt ready-unread-head-allows-pass. 34a: refuse and retry on a failed read. 34b: keep. A refuter earlier refuted 34a and proposed 34d.

Read, all of it, before you plan:
- docs/decisions/ready-mcp-mark-guard.md on main, whole, and its git history (why the second read and the allow-on-failure exist).
- The debt ready-unread-head-allows-pass and the test file named above; test A6 that PR 4147 merged.
- The code at the places named above, and READY_HOOK_BUDGET (hooks/guard_merge.py about :480-488, 50 s under the 60 s hook kill in settings.json).
- The owner's earlier words on this question, on the Sim Manager's open sheet C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\claude-settings-open-work.md, lines 180 to 245 (the NIGHT RUN block, Dec 2 morning): his 08:52 "why would this exist given all ive been asking you to on the held lane / load management side that id want a static 50s budget here", his words near line 199 on a hook that takes so long the main session has moved on, his 09:17 "did u ask a refuter on this alrdy?", his "why would it do it this way" (and the Audit Explore's git-history read logged there), and his FIXED NUMBERS ruling at 10:27 (the only fixed time or size numbers are ones an outsider enforces on us). Quote each word for word with its time.
- docs/decisions/outsider-fixed-numbers.md and hooks/limits.json on main: is the 50 s budget a self-set number that his ruling bars, and what replaces it?
- Decisions draft-until-reviewed and pr-review-record where they touch the ready mark.

Task: list every nuance the three options hide (the budget number, what happens to a mark when a hook is slow, messages arriving during a slow hook, the page rule and the ready rule sharing one read, what a failed read means for a lane, any owner sentence that already answers part of it). Then write the question again for the owner in this form: Goal; Problem (stake); one to three Based on lines with their kind; a Departs from line (what on main, an em dash, what changes); options, each with Gain and Lose as effects on the owner; your pick first. Say which parts the owner's own words already settle, so they are not asked again. For each option: files and symbols touched, the red test, the cost in process starts and network reads per ready mark, and how it fails.

Rulings to weigh as arguments: outcomes-mechanize-rules; outsider-fixed-numbers; guard-guards-mistakes-only; verification-report-unknown-reads (a read that could not run is unknown, never clear); building-fix-cause-not-symptom.

Report, at most 40 lines.

## Plan, word for word (Plan agent, returned 20:26 CST Dec 2, 2026)

The pick is 34d, reading the head once. The question also hides a second choice, the budget numbers. The 10:27 fixed-numbers ruling makes that a live choice, so the question below asks both.

**Premises** (origin/main 38a2326bf2)
- P1 [read] The mark rule reads the head again, and allows the mark when that read fails or has under 1 s left. Source: hooks/guard_merge.py:2843-2854. Holds.
- P2 [read] Case 2b pins that allow. Source: tests/guard/s43727-ready-hook-budget.py:171-184. Holds.
- P3 [read] The page rule (records-page-ready) reads the same head first, and exits on stale or unknown. Source: merge/merge.py:6304, hooks/guard.py:3212-3217 and :3866-3870, guard_core.py:2409-2462. Holds, but nothing passes that head to the mark rule: `read_pr` reads with memo=False (merge.py:1551), and each rule builds its own Host (guard_merge.py:558, :2848). 34d therefore needs a handoff.
- P4 [notes] "the 50 s budget stays as a ceiling" (refuter, sheet:219). Fails: it predates the 10:27 ruling and decision outsider-fixed-numbers (45a approved 11:25).
- P5 [read] "The 60 s is ours." Partly fails. Decision guard-hooks-fail-closed:10 records "The PreToolUse `guard.py` hook timeout is 60 s (owner, 2026-10-14)", so the owner picked it. The app's default for command hooks is 600 s (source quote of the `agent-hook-timeout` row in hooks/limits.json). The 60 has no row in limits.json. Nobody picked the 10 s margin that gives 50, or the 40/10/20 splits.
- P6 [notes] "No reason recorded" (sheet:249). Holds for reading twice. Fails for the allow: decision line 15 says it rests on the page rule refusing an unreadable head first (commit 98bf98ef3c, Nov 21). Commit 4fd8e16c75 (Nov 22) added the shared 50 s budget to stop a 70 s run past the kill, and that is what made 2b possible: a fix to one hole opened another (`building-fix-cause-not-symptom`).
- P7 [read] A killed hook lets the call through ("No guard carries `onFailure`", guard-hooks-fail-closed:10). Holds, so some stop under the kill is still needed.
- P8 [read] docs/map/ has no entry for either ready rule. A gap, not blocking.

**Nuances the three options hide**
1. The budget: 50 is the owner's 60 minus a 10 s margin nobody picked. Page read 40 (guard_merge.py:479), cleanup 10 (a copy at guard_merge.py:480 and merge.py:6296), agent-scan reserve 20 (`READY_MARK_READ_TIMEOUT`, :2627, :2791). Under the ruling only the 60 may stop a run, and only once it has a row.
2. A slow hook: past 60 s the app kills it and the mark lands unjudged. Under 50 s the page read refuses as unknown: debt ready-mark-read-timeout-refusal logged five false refusals at 39 s on Dec 1. That debt is the owner's "random fail" case, and no option here fixes it.
3. Messages during a slow hook: unknown. That is app behaviour, not in this repo. What is known: a refusal is the result of that same call (`guard_core.refuse`), never a later message. 34a adds wait inside the call; 34d removes one read.
4. One shared read: under 34d both rules judge the same head. That head is read before the worktree and the transcript scan, so the head can now move during the whole page read, not only during the scan as today.
5. A6 (PR 4147) pins the 20 s reserve, which exists only to give the head read time (:2767, :2791). With no head read, the reserve only refuses a valid agent pass. A6 flips if the reserve goes. Not settled: it is a sub-option below.
6. Lint: `lint/find_time_pinned.py` (:20, :113) fails any added line that binds a seconds literal under `--check --base`. So each rewritten constant must read through `limits.limit()` or be deleted.

**Settled by the owner's words, not asked again**
- 09:17 CST Dec 2: "but does that prevent a message from coming in, i also don't want it to be that the hook takes so long that maybe the main session's alrdy progressed a lot and then it sees a random fail from 2 mins gao yanno?" This rules out a retry inside the hook (34a).
- 10:27 CST Dec 2: "the only fixed nubmers i want anywhere like time/size/etc are for outsiders enforcement on us, for example the amount of tokens a sesison will read in a handoff, the duration a check needs to be to not time out on another platform, etc, i never wanna be the imposer of any of them, and i only want to oblige to the ones that need them and i want them clearly noted in one referenceable area so they can be changed in one spot and others just point to it yanno? (ig glossary?)" This bars 50/40/10/20.
- Answered by P5, P6 and nuance 1:
  - 08:52 CST Dec 2: "why would this exist given all ive been asking you to on the held lane / load management side that id want a static 50s budget here"
  - 09:49 CST Dec 2: "whytwice btw? as in like a retry?" Two rules, not a retry; 34d ends the double read.
  - 09:49 CST Dec 2: "isn't this also built by us tho" (on the 60 s)
  - 10:27 CST Dec 2: "why would it do it this way"
- 09:17 CST Dec 2: "did u ask a refuter on this alrdy?" Yes; it started 09:22 and refuted 34a.

**Question 34, rewritten**
- **Goal:** a PR never goes ready on a head nobody read.
- **Problem (stake):** a pass for another head lets the mark through when the page read and scan use up the 50 s, or when a GitHub read fails (debt ready-unread-head-allows-pass). The 50 s is itself a number nobody picked.
- **Based on:**
  - [read] guard_merge.py:2843-2854, and case 2b
  - [ruling] owner, 10:27 CST Dec 2; home: decision outsider-fixed-numbers
  - [read] guard-hooks-fail-closed:10, the owner's 60 s from Oct 14
- **Departs from:** decision ready-mcp-mark-guard line 15, "a head that cannot be read pass this rule" — the mark reuses the head the page rule read, and refuses when there is none. Cost line 28 loses the second read.
- **(d+), my pick:** 34d, plus delete the 20 s reserve, plus a limits.json row for the owner's 60. The 40/10 splits get rebuilt on that row in step two of outsider-fixed-numbers.
  - Gain: no mark on an unread head, one GitHub read fewer per mark, and every stop traces to your own 60.
  - Lose: A6 and case 1 change, and the budget work lands in a second PR.
- **(d):** 34d only. 50/40/10/20 stay until step two.
  - Gain: the smallest diff.
  - Lose: numbers nobody picked keep stopping runs for now.
- **(a):** refuse and retry.
  - Gain: nothing over (d).
  - Lose: longer hooks and false refusals, which is your 09:17 worry.
- **(b):** keep as is.
  - Gain: no work.
  - Lose: the hole stays open, against `verification-report-unknown-reads`.

**Per option**
- **(d) and (d+), files:**
  - guard_merge.py `ready_page_read`: keep (number, head) per (selector, repo) in a per-process dict beside `_READY_START` (:482).
  - `ready_mark_hit` (:2814): delete the read and both allow branches (:2843-2854); refuse when no page head was kept.
  - The handoff, unsettled: `self.head` beside base and branch in `Host.pr` (merge.py:1558; no `self.head` exists today), or a tuple returned from `ready_page_state` (merge/test_merge.py:13831 class).
  - The s43727 fake page read (:60-63) must supply the head.
  - (d+) also deletes :2627 and :2791.
- **(d) and (d+), red tests** (test-practices P2, P3, P5):
  - 2b flipped: a mark after a page read that used the whole budget, with a pass for another head, is refused and names ready-mcp-mark-guard.
  - New: no second PR read after the page read.
  - Control: a pass on the page read's head is allowed.
- **(d) and (d+), cost and failure:** 0 extra process starts and 0 network reads per mark. Today the second read costs 1 gh start and 1 read, plus 1 list read for a branch or empty selector. It fails closed: a missing handoff refuses.
- **(a):** the same function with a loop. Costs 1 to k gh starts and reads. Fails as a false refusal under load.
- **(b):** no change. It fails open, as the debt says.

**Acts for (d+), in order**
1. Test author rewrites 2b, case 1 and its control, and A6, adds the no-second-read case, and records the red run on 38a2326bf2 through `bin/red-run`.
2. Builder makes the code change. It also rewrites the comments at guard_merge.py:472-477 and :2621-2626, the docstrings at :2767 and :2817, and the s43727 header (:1-17).
3. Record writer rewrites decision lines 15 and 28 and deletes debt ready-unread-head-allows-pass.
4. A second PR adds the limits.json row (60, owner_picked, 2026-10-14) and rebuilds the splits on it.

Checks: `verdict` on the ready-mcp-mark-guard and records-page-ready guard test families, and `lint/find_time_pinned.py --check --base origin/main` PASS. The change moves a guard's verdict, so a fresh reviewer reads it. Merge under merge-practices M3 and M6.

Source of the brief: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\ready-head-read-plan.md
