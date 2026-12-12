# Brief: every model-judge hook moves to the app's 600 s limit (plan only, read only)

Repo swlshiv/claude-settings, read at origin/main (`git fetch -q origin main`; `MSYS_NO_PATHCONV=1 git show origin/main:<path>`). Step `step:judge-hooks-app-limit`. Write no file.

## The owner's words (by Mac mail aa971c5b4c50)

01:38 CST Dec 4, 2026, on question 86: "86e approved and we follow up later".

86e as the Mac lane put it to him: every model-judge hook moves to the app's 600 s limit now (the existing `command-hook-timeout` row, as ruling 58b did for the guard), per hang-stop R2 "no arbitrary time limits, only hangs" (owner, 10:49 Nov 23). Keep each call's `duration_ms` and `duration_api_ms` (hooks/decision_watch.py about line 731, dropped today) on the line it already writes, so each limit can later be cut to a measured value. "We follow up later" is that draw-down: a later step, not built now. It replaces 81b's 45 s (PR 4264, the reply judge) and ruling 77c (keep today's limits).

Build nothing beyond these words without a question first.

## Read first

- `ledger/group-plans/judge-timeout-under-load-plan.md` in this folder: its judge list (section 1-2), Act 2 and Act 3, Q1.
- hooks/limits.json and its reader hooks/limits.py; settings.json hook entries and their `timeout` values; decisions `guard-hooks-fail-closed` (58b), `outsider-fixed-numbers`, `hang-stop`, `reply-judge-samples-never-refuses`.
- PR 4264 (branch `reply-judge-limit-45`, head 6ce21a616; marked ready, it may have merged when you read): hooks/reply_judge.py reads `limits.limit("reply-judge-model-seconds")`.
- How 58b moved the guard: search `command-hook-timeout` on main.

## Answer in the plan

1. The list of every model-judge hook and every model call inside a hook: file and symbol, the hook's kill in settings.json, the call's own inner limit, and what a timeout does today (blocks, refuses as unvetted, fails open, silent pass on an app kill).
2. For each, the change: which numbers move to the `command-hook-timeout` row. State plainly whether the inner model-call limits move too. The Sim Manager's reading: his "every model-judge hook" with hang-stop R2 covers both the hook kill and the inner limit, since both are ours and guessed. Check that reading against his words and the records, and say if a record contradicts it.
3. The margin question: with hook kill and inner limit both at 600 s, a slow judge is killed by the app before it can say UNKNOWN (a silent pass; rule verification-report-unknown-reads). Give the smallest design that keeps the judge's own UNKNOWN or Unvetted answer ahead of the app's kill without a guessed number (for example the inner limit derived from the row minus a measured tail, as PR 4210 derives the ready-mark budget from the 600 s kill). Name the source of every number.
4. What a Stop can now wait: the worst case in seconds per Stop hook chain, and for an async hook. State it as cost; it is his ruling, not a reason to stop.
5. The duration fields: where `invoke_model` drops them, the line each caller already writes, and the smallest change that keeps both fields on that line. No new log, no new file, no new process (rule outcomes-mechanize-rules); name the reader of the line.
6. Records to rewrite in place: 77c's home, 81b's home (reply-judge-samples-never-refuses), hooks/limits.json rows and their `source_kind`, any cost sentence a pin reads.
7. Red-first tests (decision test-practices: extend before add, count not wall clock), files a builder touches, and how many PRs. One PR unless files force a split.
8. The CI-only steps a Windows ready pass does not prove and that this diff reaches (settings.json and hooks/ changes): name them.
9. Questions for the owner, in his question form, only where the work departs from his words above.

Report: 70 lines or fewer, big rocks only. Premises in the form `P1 [read|measured|notes] ... Source. Holds or fails.`
