# Brief: step:judge-hooks-app-limit, second PR (plan it, against origin/main)

Task: plan the second PR of step:judge-hooks-app-limit in swlshiv/claude-settings. PR 4277 (merged as 3455220a1) moved the six model-judge hook limits in settings.json and the reply judge's and the fail-open judges' inner limits to the 600 s command-hook-timeout row of hooks/limits.json. The second PR finishes it: every judge whose own inner limit PR 4277 left fixed.

Owner words that govern (add nothing beyond them):
- 01:38 CST Dec 4, 2026, by Mac mail, on option 86e (every model-judge hook moves to the app's 600 s limit; each call's duration_ms and duration_api_ms stay on the line it already writes): "86e approved and we follow up later".
- 09:26 CST Dec 4, 2026, in the Sim Manager's chat, on options 92b (a flat 600 s) and 92c (raise those hooks above 600 s): "one of these, the goal is that ok first let's just ensure they're not timing out as in bandaid for now and then we measure and cut as we can". He also asked: "three judges? i thought it was more than 3": the PR must NAME EVERY judge whose own limit PR 4277 leaves fixed.
- Home: decision outsider-fixed-numbers (docs/decisions/), with decisions guard-hooks-fail-closed and hang-stop (R2 "no arbitrary time limits, only hangs").

Picks, not owner rulings (he was told; he may overrule):
- 92b: a flat 600 s. Every limit left fixed is raised to the 600 s row, and main's margins are kept (where main sets an inner limit below its outer hook limit by a margin, keep that margin under 600 s). Reason: the app's hook docs name no maximum above 600 s, so a higher value is unmeasured.
- 94b (the Mac lane's pick): one guard-log line per judge call with its two durations (duration_ms, duration_api_ms), read later by step:judge-limits-drawn-down-to-measure. A log needs a named reader: name that step as the reader, and state the cost (lines written per judge call) in the record, with a test that proves the cost.
- 93a (the Mac lane's pick): the typed-prompt hook (UserPromptSubmit) keeps the app's 30 s default. Out of this PR.

What the plan must give:
1. A census, read from code at origin/main, of every model-judge call site: file, symbol, the outer hook limit (settings.json entry) and each inner limit (a timeout passed to the model call or subprocess), with its present value and where that value lives (hooks/limits.json row or a literal). Mark each: moved by PR 4277, or left fixed. Answer his "more than 3?" with the count and names.
2. For each one left fixed: the new value under 92b, the margin kept, and whether it fails open or closed at its limit (decision guard-hooks-fail-closed). A hook cut at its app timeout has its output discarded and the action goes on unless `onFailure` is `block`: say for each fail-closed judge what happens at 600 s today and after, and whether that is a safety hole (a guard that lets through an act main refuses).
3. The 94b line: its home (one function), its fields, its cost, its reader, and the test.
4. Tests first: which existing cases cover each limit (extend before add, decision test-practices P12), each new case, and the red on main for each.
5. Records to rewrite in place (outsider-fixed-numbers, hooks catalog rows, any record that quotes an old value), found by grep of the old values.
6. The order of acts for one PR (test-author, builder, record-writer, review rounds), the files each touches, collisions with open PRs (read the open PR list by REST and their files), and what stays out (step:judge-limits-drawn-down-to-measure; step:hook-changes-live, a Mac build).
7. Premises, each marked read, measured, notes or assumed, with file and line.
8. Questions for the owner, in question form (Goal, Problem with its stake, Based on, a `Departs from:` line, options with Gain and Lose, a recommendation), only where the work departs from his quoted words or main's behaviour. None is asked if the code or the words above settle it.

Earlier plans to read first (whole): ledger/group-plans/judge-hooks-app-limit-brief.md, judge-hooks-app-limit-plan.md, judge-hooks-app-limit-plan-refuter.md, judge-hooks-app-limit-pr1-brief.md, judge-timeout-under-load-plan.md (Act 3), all under C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\. Code: C:\Users\ShivamSemwal\Clones\claude-settings (read origin/main by `git show origin/main:<path>` after `git fetch -q origin main`; switch no branch).

Limits on you: read only; run no suite; no whole cheap-lints and no whole heavy suite (the owner's rule for every agent; it wins over a general contract line). Report the plan itself, 150 lines or fewer, plain short sentences, every id with a short plain name.
