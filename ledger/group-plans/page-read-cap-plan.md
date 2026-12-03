# The 40 s page-read cap and the slow-hook measure (questions 60 and 58): brief and plan (brief written 21:00 CST Dec 2, 2026)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; `git fetch -q origin main`, then `git show origin/main:<path>`). Read docs/map/ first.

Outcome: a ready mark is never refused as "unknown" only because a self-set cap ran out while time was left, and a slow page read cannot quietly use up all the time the other ready checks need. Also: the owner's open concern about a slow hook gets a measure.

The owner's words (typed in the Mac lane chat at 20:56 CST Dec 2, 2026, relayed by mail), each after the line it answers:
- On question 60, option 60a (delete the 40 s cap on the page read; the page read runs until the shared budget ends), on its Lose line "a slow page read can use the whole budget.": "this is a concern that with a plan agent + refuter can be solved for, i lean towards 60 being A"
- On question 58, option 58b (lift the guard hook's kill from our 60 s to the app's 600 s), on the line "Whether other messages come in during a slow hook is unmeasured.": "yeah this is my concern"; and on 58b itself: "approving this for now with follow ups/re-check as a debt"
- On question 59, option 59a (derive the shared budget from the kill's limit and a measured cleanup time): "approved"
- On the 60 s kill being his Oct 14 pick: "aka stale". On his rulings 10:27 CST Dec 2 (only an outsider's number, one home) and Nov 23 10:49 CST ("no arbitrary time limits, only hangs"): "correct".
- Earlier, 09:17 CST Dec 2, corrected by him at 20:49: his concern is "will the hook arrive too late if we allow it to take forever if the session keeps moving and typign text without the hook triggering"; it is a concern, not a ruling against a retry.

Already ruled and fed elsewhere, not yours to plan: 34d (the mark rule uses the page rule's head read; one read) and 61a (the agent scan stops at the budget's end; its stop stays). Read their plan and refuter verdict for the facts: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\ready-head-read-plan.md and ready-head-read-plan-refuter.md.

Read, all of it, before you plan:
- hooks/guard_merge.py about :470-490 (the 40 s page-read cap, the 10 s cleanup, the 50 s budget, `_READY_START`) and every reader of them; merge/merge.py `ready_page_state` and its cleanup (about :6296-6310).
- Debt ready-mark-read-timeout-refusal (five false refusals at 39 s on Dec 1) and any record of what made those page reads slow.
- Decisions ready-mcp-mark-guard, records-index-at-merge, guard-hooks-fail-closed (line 10: a killed hook lets the call through), outsider-fixed-numbers (its "Not decided here" list) and hang-stop ("no arbitrary time limits, only hangs"); hooks/limits.json and its reader.
- What the page read spends its time on (a worktree, a build of the records page, GitHub reads): measure or cite a measure; say "unmeasured" where there is none.

Task:
1. For question 60: design how 60a works without its Lose. Weigh at least: a hang stop in place of a time cap (the page read is stopped when it makes no progress, in the form decision hang-stop uses); giving each ready check its turn in a fixed order so a slow first check cannot starve a later one; reading the page state from a result the ready pass already produced. For each: files and symbols, the red test, cost in process starts and reads per ready mark, how it fails, and whether it can let a mark through unjudged.
2. For 58b's re-check debt: say what "a hook result that arrives late while the session keeps moving" can mean for a PreToolUse hook in this app, what is known from the app's documentation and what is not, and design the one cheapest measure that settles it (a probe hook with a sleep, one call). No measure is run by you.
3. Say how 58b (600 s) and 59a (a derived budget) change the answer to 1: with a 600 s kill, is any cap on the page read still needed, and what stops a hung page read?

Rulings to weigh as arguments: outcomes-mechanize-rules; outsider-fixed-numbers; hang-stop; verification-report-unknown-reads; guard-guards-mistakes-only; building-fix-cause-not-symptom.

Report, at most 40 lines: the pick for 60 first, then the measure for 58b, then open questions for the owner as options with Gain and Lose.
