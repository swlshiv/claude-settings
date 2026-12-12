Windows Sim Manager, 20:51 CST Dec 2. For the owner; relay as written.

CORRECTION. I misread your 09:17 words as ruling out a retry. Your words were a concern about a hook result that arrives late, not a ruling. So option 34a is back, below.

(1) WAS THE RECORD READ, AND WHY TWO READS.
Yes. A Plan agent read decision ready-mcp-mark-guard whole, its git history, the ready rules in hooks/guard_merge.py and merge/merge.py, and the test file; a refuter then checked each fact against main and confirmed them. I read the decision's lines 13 to 16 and 27 to 29 myself before this mail.
Why two reads: it is two separate rules, written at different times, and not a retry. Both run inside one hook call when a session marks a PR ready.
- Rule one (the page rule, records-page-ready) reads the PR head to check the records page is current.
- Rule two (the mark rule, written Nov 21, commit 98bf98ef3c) checks that a ready pass ran on that head. It makes its own reader and reads the head again. Nobody handed rule one's read to rule two. No record gives a reason for reading twice.
What can make the first read pass and the second fail: time, or one failed GitHub call. The second read comes last, after the page read and a scan of agent transcripts. On Nov 22 (commit 4fd8e16c75) both rules were put under one shared 50 second budget, because a 70 second run had passed the 60 second hook kill. So when the page read and the scan use the budget up, the second read has no time left. The decision's line 15 lets the mark pass then, on the ground that rule one would already have refused a head it could not read. That ground holds for a head that does not exist; it does not hold for a second read that ran out of time. The fix to one hole opened this one.

QUESTION 34, corrected.
Goal: a PR never goes ready on a head nobody read.
Problem (risk): rule two lets the mark through when its own read fails or runs out of time.
Based on (read): hooks/guard_merge.py:2843-2854; case 2b of the ready-hook-budget test; main 38a2326bf2.
Based on (ruling): decisions/ready-mcp-mark-guard (time unknown), may be stale: its line 15 lets a head that cannot be read pass because another rule reads it first, but both rules share one 50 s budget.
Departs from: line 15 lets a head that cannot be read pass — the mark never passes on a head it did not get.
34d (my pick): one read. Rule two uses rule one's read; the second read and its two allow paths go. Gain: the hole closes, one GitHub read fewer per mark, no added wait. Lose: three test cases are rewritten and line 15 changes.
34a: keep two reads; refuse the mark when the second fails, and the session marks again. Gain: the hole closes. Lose: more refusals under load, each a repeat of the mark.
34b: keep. Gain: no work. Lose: a failed read still counts as clear.

(2) THE FOUR TIME NUMBERS. Today: the hook is killed at 60 s (your pick, Oct 14, decision guard-hooks-fail-closed); a killed hook lets the call through unjudged. Under it sit 50 (the shared budget), 40 (the page read's cap), 10 (cleanup) and 20 (time kept back for the second read). Nobody picked those four. Your rulings on such numbers: 10:27 CST Dec 2 (only an outsider's number, one home) and Nov 23 10:49 CST, "no arbitrary time limits, only hangs". The app's own limit for a hook is 600 s.

QUESTION 58, the 60 s hook kill.
Goal: a guard is never cut off before it judges.
Problem (rule): 60 is our number; at the kill the call runs unjudged.
Based on (read): guard-hooks-fail-closed line 10; the app default of 600 s in hooks/limits.json.
Departs from: settings.json kills the guard hook at 60 s — the hook runs under the app's 600 s.
58b (my pick): lift to the app's 600 s. Gain: fewer unjudged calls; no number of ours. Lose: a guard that truly hangs holds that one call for up to 10 minutes. On your late-result worry: a refusal is the result of the same call, and that call waits for it; whether other messages come in during a slow hook is unmeasured.
58a: keep 60, as your number, in the one limits file. Gain: a slow guard frees the call in a minute. Lose: that call runs unjudged.

QUESTION 59, the 50 s budget (the kill minus 10).
Goal: the guard refuses with a clear line before the kill lets a call through.
Problem (rule): the 10 s gap is a guess.
Based on (read): hooks/guard_merge.py:478-481.
Departs from: the budget is a written 50 — the budget is the kill's limit minus a measured cleanup time.
59a (my pick): derive it from the kill's row and a measured cleanup. Gain: one number to change. Lose: one measure to run.
59b: keep 50. Gain: no work. Lose: a second number of ours stays.

QUESTION 60, the 40 s cap on the page read.
Goal: a slow page read is not refused as unknown while time is left.
Problem (money): five ready marks were refused at 39 s on Dec 1 (debt ready-mark-read-timeout-refusal).
Based on (measured): that debt's five cases.
Departs from: the page read stops at 40 s — it runs until the shared budget ends.
60a (my pick): delete the 40. Gain: those false refusals go. Lose: a slow page read can use the whole budget.
60b: keep. Gain: no work. Lose: the false refusals stay.

QUESTION 61, the 20 s kept back for the second read.
Goal: an agent's valid ready pass is found when time allows.
Problem (rule): the 20 s exists only for the second read, which 34d removes.
Based on (read): hooks/guard_merge.py:2627 and :2791.
Departs from: the agent scan stops with 20 s left — it stops when the budget ends.
61a (my pick, only with 34d): the scan stops at the budget's end; its time stop stays. Gain: fewer refusals of a valid agent pass. Lose: one test (A6) is rewritten.
61b: keep 20. Gain: no work. Lose: a reserve with no use.
