# The head-read window in the ready-mark hook (question 63): brief and plan (brief written 22:51 CST Dec 2, 2026)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (do not switch branch; `git fetch -q origin main`, then `git show origin/main:<path>`; the change under review is draft PR 4180, branch ready-one-head-read: read its diff with `gh pr diff 4180` and its files with `git fetch -q origin pull/4180/head` then `git show FETCH_HEAD:<path>`). Read docs/map/ first.

Outcome the owner wants: a pull request never goes ready on a head that no ready pass saw, the ready-mark hook reads the head once and shares it (his 34d), and the fix does not cost a lane more time than the mistake it stops.

History, in order. Read these before you plan: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\ready-head-read-plan.md, ready-head-read-plan-refuter.md, ready-head-read-questions-58-61.md, page-read-cap-plan.md, page-read-cap-plan-refuter.md and page-read-cap-caveats.md (same folder).
- Two rules run in one ready-mark hook call: the page rule (reads the PR head first) and the mark rule (checks that a ready pass ran on that head). On main the mark rule reads the head a second time after its scan of agent transcripts, and lets the mark through when that second read fails.
- Owner, 20:56 CST Dec 2, on option 34d (one read; the mark rule uses the page rule's read): "approved, even if they are two separate concepts, given they're employed at the same tiem, they should have a shared space / read". On 61a (the agent scan stops at the budget's end): "approved".
- PR 4180 builds 34d. Its round 1 review FAILED on one point: with one read taken before the agent scan, a commit pushed during the scan (up to the budget's length, 50 s today) is marked ready with no pass on it. Main read the head again after the scan.
- Question 63 went to the owner with: 63a accept the window and write it in the decision; 63b one read taken after the agent scan (the page check moves below the scan); 63c keep a second read at the mark, refusing when it fails.
- Facts read from the code at PR 4180's head by the lane (not run): a commit pushed in the window can be marked ready but cannot merge unproven, because the mark starts CI on the new head and the merge confirm needs the live head's own run green (merge/merge.py:6597, :6622); the ready-PR push guard does not catch it (the PR is still a draft at that push; guard_merge.py:668); the confirm's --head check compares only the sha the caller passes (merge.py:6430, :6523). Builders and test authors push to the lane branch before they stop (agents/builder.md:11, agents/test-author.md:25), and lanes run them in the background, so "mark ready while an agent still runs" is a mistake Claude can make. The ready pass's own push fails on a racing agent push, and a push between the pass and the mark is refused by the mark rule (guard_merge.py:2847-2850).
- Owner, 22:49 CST Dec 2 (typed in the Mac lane chat, relayed by mail), on question 63: "i think 63b or 63c and it jsut depends on further analysis to decide". On "The cost is one CI cycle on an unproven head, not a bad merge.": "yeah but a whole ci cycle bruh? isn't that gonna cause more time or no?". On "The case is a likely Claude mistake in form, since lanes run builders that push in the background. How often an agent runs at mark time is unmeasured.": "this itself can be improved by briefs work no?". On the question as a whole: "ok it seems like the options of whats best keep flip flopping between a b and c, if we can't find a consensus on it then it waits till tomorrow unless if it tries one more plan + refute round on it now with this additional back and forth context to see". So 63a is out.
- Also ruled tonight and coming to the same hook: 58b (the hook's kill goes from our 60 s to the app's 600 s), 59a (the shared budget is derived from the kill's limit and a measured cleanup; the clock starts at hook start), 60a+ (owner 22:49: "approved": delete the 40 s page-read cap; take the page verdict from the ready pass when the session's transcript can be read; keep the live page read only for the no-transcript case, with one log line there). Under 60a+ the hook reads the transcript and the pass shas BEFORE any page work, and in the normal case does no page read at all.

Task:
1. Say exactly, with file:line at PR 4180's head and on main, where the head is read, where the agent scan runs, how long the window can be today and after 58b, 59a and 60a+ land, and what a commit pushed in that window does at each later step (mark, CI, confirm). Measure or cite; say "unmeasured" where there is no number. In particular: how long is a real CI cycle on a ready PR (cite run times on main from `gh run list` for the ready-triggered checks run, with the sample count), since the owner asks whether a wasted cycle costs more time.
2. Design 63b and 63c each as they would be built ON TOP of 60a+ (not on today's order), since 60a+ changes the hook's order anyway: files and symbols, the red tests, GitHub reads per mark, added wait per mark, how each fails (a failed read: refuse, never pass), and whether it re-opens the hole 34d closed or the hole commit 4fd8e16c75 closed. Say plainly whether, once 60a+ lands, "one read after the scan" is simply the natural order and 63b costs almost nothing, or not.
3. Weigh a third route the owner points at: stop the mistake at its source. A lane marks ready while its own agent is still running or has an unpushed or just-pushed commit. Could the mark hook, or the ready pass, refuse a mark while an agent of the session is still running (the hook already scans agent transcripts), and what would that cost and miss? What would a brief or role-text change alone do (agents/builder.md, agents/test-author.md, the lane brief), and why is text alone not enforcement under rule outcomes-mechanize-rules?
4. Give ONE pick with its reasons, and say what evidence would change it. The owner wants consensus between you and a refuter, not another flip: name the single strongest argument against your pick and answer it.

Rulings to weigh as arguments: outcomes-judge-by-outcome; guard-guards-mistakes-only; verification-report-unknown-reads (a failed read is unknown, never clear); outsider-fixed-numbers and hang-stop (no number of ours); building-fix-cause-not-symptom; outcomes-mechanize-rules.

Report, at most 45 lines: the pick first, then the facts with file:line and measures, then the build (files, tests, cost), then what would change the pick.

## Plan, word for word

# Question 63 plan, word for word (returned 23:06 CST, word for word)

**Pick: 63b, one head read taken after the agent scan. Build it inside the 60a+ lane, on PR 4180's branch (one head read). PR 4180 should not merge alone: on its own it is 63a for the interval, and 63a is ruled out.** Once 60a+ lands, 63b is main's own order with the page read's head read removed. Compared with 34d it adds no read and no wait. 63c on top of 60a+ is 63b plus a read that serves nothing. No guard for the third route.

**Premises** (main 2c7e156a5, PR 4180 head 57dcaa4456)
- P1 [read] Main reads the head a second time after the scan and allows the mark when that read fails. Source: guard_merge.py:2834, :2843-2854. Holds.
- P2 [read] PR 4180 reads the head once, when the page read starts (merge.py:6305, `Host.head` :1564, handed over at guard_merge.py:567-568), before the scan (:2838). Holds.
- P3 [read] A commit pushed in the window gets marked ready, and confirm needs that commit's own run green. Source: merge.py:6597, :6622. The push guard skips drafts (guard_merge.py:668). Holds.
- P4 [notes] "The ready pass's own push fails on a racing agent push." Not checked: unknown.
- P5 [ruling] 63a is out; the choice is 63b or 63c (owner, 22:49 CST Dec 2; NO HOME YET). 34d and 61a were approved at 20:56. Holds.
- P6 [notes] "Under 60a+ the hook reads the transcript and pass shas before any page work." Ambiguous: page-read-cap-plan.md:50 says 60a+ "reads the head, then the pass shas". Built that way, 60a+ keeps the window open. This is the crux.
- P7 [read] Builders and test authors push before they stop: agents/builder.md:11, agents/test-author.md:25. Holds.

**Window: from the head read to the mark landing**
- Main: about zero (the second read at :2848-2852 comes after the scan). The gap from hook exit to the mark landing is unmeasured.
- PR 4180 today: the page work (up to 40 s, guard_merge.py:555, plus 10 s cleanup, merge.py:6322), then the main transcript read (no limit, outside the clock), then the agent scan to the budget's end (:2794). Up to 50 s plus the transcript read.
- PR 4180's order after 58b and 59a: up to the derived budget, about 600 s minus a measured tail. 60a+ as its plan is written: the transcript read plus the scan. 60a+ with 63b: main's size again.
- Scan measured on this machine (~/.claude/projects, 22:5x CST): agent files per session median 13, p90 206, max 848. The largest session's 4 MB tails total 665 MB and took 43 s to read raw. Parse time is unmeasured. So the 50 s can run out today.

**What a commit X' pushed in the window does at each later step**
- The PR is still a draft, so the push is allowed. The draft run skips every job (checks.yml:26-28). The mark passes, and the ready run starts on X'.
- CI cycle: 209 of 1000 `pull_request` checks runs (Nov 27 to Dec 3) took 5 min or more. Draft runs are all 2.5 min or less, so this filter only approximates "ready-triggered". Median 37.6 min (p25 29.3, p75 44.3). The 30 failed runs had a median of 40.2 min, so a red run does not end early.
- Confirm needs X''s own run green. A stale page is healed (merge.py:6352). Confirm reads no review record: `live_review_state` is called only from `reviewed_read` (merge.py:7664, :7668). Whether a guard checks review at confirm: unknown.
- On "a whole CI cycle?": if X' is good, its run is not wasted, because it has to run either way. The real stake is that X' skips the ready pass (ready checks, page rebuild, main merge; merge.py:6231-6235) and can merge on green CI alone, unreviewed. A broken X' shows red about 40 min later, against seconds for the local ready checks (test-author.md:24). A refusal instead costs one more ready pass. That time is unmeasured; the only record is about 20 min under load (page-read-cap-plan P3).

**Build 63b inside the 60a+ lane**
- guard_merge.py:
  - `ready_page_read` takes the transcript and runs `_ready_pass_shas` once. Keep the result per process for `ready_mark_hit`.
  - Then make one `host.pr_number` + `host.pr` read, under `shared_deadline` set to the time left before the kill minus the exit tail.
  - Fill `_READY_PAGE_HEADS` after the scan, not before.
  - No transcript: `ready_page_state` runs as today, with its own single read. The mark rule passes there (:2829).
- guard.py :3214/:3218 and :3871/:3873 pass the transcript. merge.py keeps `Host.head`.
- GitHub reads per mark: 1 pull request read, plus 1 list read for a branch, URL or empty selector. Same as 34d. Added wait: 0.
- How it fails: a failed read, or no time left, refuses with the unknown reason (guard-hooks-fail-closed). It never passes, so 34d's hole stays closed.
- The hole commit 4fd8e16c75 closed (the shared 50 s budget, a run past the kill) stays closed only if the read sits inside the kill. Under 61a the scan runs to the budget's end, so 59a's measured tail must include one head read.
- 63c on top of 60a+: 1 more gh start and read per mark, plus one round trip of wait (unmeasured).
- Departs from: page-read-cap-plan.md:50 reads the head before the pass shas — 63b reads it after them.
- Departs from: 61a assumed only cleanup follows the scan — now a head read follows it, inside the tail.
- Red tests (test-practices P2 via `bin/red-run`, P3, P5 synthetic clock, P7, P11):
  1. The head changes during the scan and the pass is on the old head: refused by ready-mcp-mark-guard, naming the new head. Red on 57dcaa4456, green on main.
  2. Exactly one `pr()` read, after the last agent-file read.
  3. The head read raises: refused as unknown. Red on main (case 2b).
  4. The scan spends the whole budget: refused, never allowed.
  5. Control: the head does not move and the pass is on it: allowed.
- Order: land with 59a and 58b. On today's 50 s, a scan that runs to the end leaves the read 10 s or less, and on heavy sessions that means refusals: safe, but the owner's late-fail worry. The change moves a verdict, so a fresh reviewer reads it. Merge under M3 and M6.

**Third route: refuse a mark while an agent runs**
- The check already exists: `background_work_running` → `stall_watch.scan_jobs` (guard_stream.py:1664). It would cost one more transcript scan per mark.
- What it misses: the batch runner's main merges into handed-in drafts (a standing grant), other sessions, the owner, and a background Bash push.
- False alarms: any unrelated background agent blocks every mark, and sessions here run up to 848 agents. That guard would soon be ignored. No reader ties an agent to a branch.
- After 63b the only gap is hook exit to the mark landing. Once the PR is ready, the agent's next push is refused by the ready-PR push guard while the run is pending or green (guard_merge.py:668-675).
- Brief or role text alone (for example, "mark ready only after each agent on the branch has reported") lowers how often this happens but enforces nothing (outcomes-mechanize-rules). The builders already push before they stop; the fault is the lane's timing. At most, name a running agent in the remedy text of `READY_MARK_REASON`.

**Strongest argument against 63b:** it puts the read behind a scan that can use up the budget, so on a heavy session it refuses late, while a read taken first runs at once. My answer: with the head read first, that same case also refuses ("no pass", when the scan stops before an older pass), or it lets X' through. 63b refuses only when the read cannot run, and that case must refuse anyway (verification-report-unknown-reads).

**Evidence that would change the pick**
- If the scan time per mark is measured large for common sessions: use a hybrid instead. Read the main transcript, then the head, and stop if a pass names that head. Make a second read only when the pass comes from an agent file.
- If the gap from hook exit to the mark is measured at seconds, with agent pushes landing in it: a narrow form of the third route earns its place.
- If 59a does not land soon: keep a tail for the head read until it does.

Files:
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_stream.py
- C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\tests\guard\s43727-ready-hook-budget.py
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\page-read-cap-plan.md
