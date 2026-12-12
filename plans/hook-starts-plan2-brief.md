# Brief for a Plan agent: cut hook process starts, second plan (Dec 4, 2026)

Repo: swlshiv/claude-settings (checkout C:\Users\ShivamSemwal\Clones\claude-settings; read origin/main; write nothing; start no test suite, no cheap-lints, no heavy command: the owner's rule for every agent, it wins over a general contract line; the PC is loaded).

## Read first

- `warm-hook-process-plan.md` beside this file (the first plan, Dec 3, with its brief and the owner's words). A refuter said REVISE on Dec 4; its findings are below.
- docs/decisions/hook-if-filters.md on main (PR 4257, merged 39f78bdadc): the `if` filters now live, its counts and its named candidates.
- `process-starts-windows-plan.md` beside this file for the counting method (a python hook wrapper is 3 starts: bash, the `$(command -v python3)` fork, python).

## The owner's words

- 14:12 CST Dec 3: "couldl eaving long running processes running instead on this device and having the small runs run on those long living processes rather than open close open close save us on here?"
- 14:20 CST Dec 3, on the rule that a timer we build starts no new long-lived process: "relatively stale ruling here"
- 14:46 CST Dec 3: "approved plan it"
- 09:26 CST Dec 4: "i thought we were looking at how we should be spawning less git small procseses every second and that there was a larger solution too of keeping things "warm" that was discussed yesterday?"

## Recount on main after PR 4257 (an audit agent, by reading code only; nothing measured on the PC)

Starts per call: plain Bash 9 (was 14 to 15 on Dec 3, 10 just before PR 4257); Edit of a .py file 6; Read of a non-.md file 0; Agent spawn at least 16 (3 PreToolUse wrappers, call_judge's `claude -p`, 2 SubagentStart wrappers); Stop at least 25 (8 entries: stall_watch, report_guard, config_watch, ruling_home, precompact_handoff, reply_judge, feedback_guard, reread_check; plus reply_judge's `claude -p`); UserPromptSubmit 6 plus 0 to 4 git. Costliest per Bash call: the guard wrapper 3 plus git, config_watch Post 3 (no `if`, fires on every Bash call), sim_boot_record Pre and Post 1 each (exits in bash, no xcrun on Windows), stall_watch 1. On this PC `python3` resolves first to the WindowsApps stub, which may add 1 per python wrapper.

## The refuter's findings on the first plan (re-check each before relying on it)

- Its base (4a80e2fe69) and counts are stale; `config_watch` on Edit and Write and `ci_wake` on Bash are already filtered.
- Exec form (`args`, no shell) is unknown and likely fails across platforms: one settings.json serves Windows, macOS and cloud Linux; each wrapper loops over `python3 python` and skips the WindowsApps stub; exec form takes one fixed command, and a wrong name makes an advisory hook fail open in silence.
- `~/.claude/settings.json` on this PC is a symlink into the live checkout at origin/stable, so a probe cannot use it: use a `--settings` file or a scratch project's `.claude/settings.json`.
- An `mcp_tool` server is also a long-lived process we build, so it needs the same rule answer as an http server.
- Simpler routes it names: (1) ONE combined Stop entry: one wrapper runs a small python entry point that imports each Stop module and runs it in-process with a try/except around each (8 hook runs become 1; gives up parallel runs, needs merged output, the stub lint and tests rewired); (2) more `if` filters (`prose_judge`, `sim_boot_record`, and a filter or fold for `config_watch` on Bash).
- Missing in the first plan: every reader of the hook `command` string must be rewired for any new entry shape: lint/check_hook_stubs.py:24, hooks/test_wrappers.py:100 and :23, lint/hook_catalog.py, lint/test_hook_platform_exit.py, lint/test_settings_matcher.py.

## What this plan must settle

1. Rank the routes by starts saved per day of real use against risk, each with its count from code: combined entry per event (Stop first; then the Agent spawn's PreToolUse and SubagentStart groups; then Bash Pre and Post), more `if` filters, exec form (only with a probe that proves one command name works on all three platforms), a warm server (http or mcp_tool).
2. For the combined entry: how the 8 Stop hooks' outputs and exit codes merge into one answer without changing any verdict (which block, which only print; fail-closed ones stay fail closed: decision guard-hooks-fail-closed); how each hook's own time limit holds inside one process (hooks/limits.json rows, the 600 s row in PR 4277); what runs in order where today it runs in parallel, and the wall-time risk; module state between hooks in one process.
3. Whether, after the cheap routes, a warm server still pays: the starts that remain per Bash call, Agent spawn and Stop. If it does not, say so plainly; if it does, restate Q1 (the rule sentence), Q2 (the guard's failure mode) and Q3 (the transport) against today's main.
4. One home per capability (rule building-one-home-per-capability): extend the existing wrapper, the existing stub lint and the existing catalog; name each reader that must change. No second home without a stated reason.
5. Tests first (decision test-practices P2 and P12): which existing cases to extend, red on a named commit; a starts-per-call assert.
6. Rollout in steps that can each be measured and undone by reverting settings.json; what a running session sees (step hook-changes-live).
7. What must not be claimed without a measure; each owner question in question form (Goal, Problem with its stake, Based on with its kind, a `Departs from: <main> — <change>` line, options with Gain and Lose, the recommended one first).

Report: a plan of at most 80 lines, big rocks only, each claim with its file and line on main, or marked unknown.
