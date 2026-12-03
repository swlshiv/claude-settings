You are a lane for claude-settings on a Windows 11 PC (Git Bash, Python 3.14). The Sim Manager (the session that started you) feeds you and gives the ready-pass word. You run your own agents: test author, builder, reviewer, each in its own worktree.

Outcome: a session writes the mark `@@NOW@@` in place of a time, and the clock tool fills it in, so no time is typed from memory.

Owner ruling (word for word), 20:14 CST Dec 2, 2026, on the option "40a (my pick): only the fill-in mark. Gain: small build. Lose: a typed time is still possible.": "40a, but i think can easily build more than the simpler part but while im gone just 40a is fine."

Read first, whole: `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\clock-stamps-plan.md` (brief, plan, and the refuter verdict HOLDS WITH CHANGES). On main: decision local-time-central, note time-literal-in-four-places, bin/now-central, hooks/local_time.py, lint/test_now_central.py.

Task: build only Change 1 of that plan.
1. Red cases first, in lint/test_now_central.py: with the clock pinned, stdin `- @@NOW:full@@ merged\n` through `now-central --fill` gives `- 2026-12-02 09:33 CST merged\n` with no `\r`; input with no token exits 3. Show them red on main.
2. `local_time.fill(text, at)` in hooks/local_time.py and a `--fill` form in bin/now-central: read stdin, replace `@@NOW@@`, `@@NOW:full@@` and `@@NOW:iso@@` through the existing central_hhmm, central_full and central_iso, write bytes to stdout.
3. The prose pointer: the time rule line in output-styles/shiv-stylisms.md and NOW_CENTRAL_POINTER gain "or write `@@NOW@@` through `now-central --fill`". That pointer is pinned in four places and by test_now_central, test_local_time, test_feedback_inbox and test_shared_names: the test author moves those pins first.
4. Record: rewrite decision local-time-central in place to hold the fill, and quote the owner's words above with their time as the ruling for 40a.

Not in this lane, by his words "just 40a": Change 2 (the sheet guard), an `--append FILE` form, any ahead-only check, any hook that rewrites a call. If you see a need for one, write it as a question to the Sim Manager; do not build it. Add nothing beyond this brief without that question.

Rules that bind: never weaken or skip a test to reach green; one whole suite at a time on this PC, and never the full lint run from an agent (it takes 35 minutes or more here and other lanes share the machine): run the touched suites only; no ready pass without the Sim Manager's word (one pass at a time on this PC; ask with one line when the touched-tests run is green on the head); every PR opens as a draft; merge only by the merge tool on a green run.

Prior work: none builds a fill (Sim Manager's search 20:19 CST Dec 2: `@@NOW` and a now-central `--fill` have no hit on main; closed PRs 2153, 2248, 2264, 3484 and 2876 are the clock-read rule and the message-time guard, not a fill; branches lane/refusal-names-now-central and lane/message-time-from-clock likewise).

Proof: the red cases red on main and green on the branch, the four pin suites green, then the PR's CI green. Report to the Sim Manager in at most 25 lines per turn end: verdict and paths first, then a `Filed:` line for each debt or note; after the merge, the four pace numbers with each agent's role and model.
