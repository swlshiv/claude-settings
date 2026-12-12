# One pick for a refuter: agents and the full quick-lint run (Dec 3)

Repo: swlshiv/claude-settings, read origin/main.

## Question
Agents (builder, test author) keep starting the full `~/.claude/bin/cheap-lints main` run on the owner's Windows PC. Five incidents: two on Dec 2, three on Dec 3 (a builder about 06:40 CST, a test author about 12:30 CST as a gate before pushing, a builder about 12:50 CST). Each agent's brief barred the run. The PC read 100% CPU on 24 cores at 13:20 CST Dec 3 from many short test processes.

Found by the guard split lane: agents/builder.md:66 and agents/test-author.md:24 on main TELL each agent to run `~/.claude/bin/cheap-lints main` after its last commit. That line came from PR 3776 (merged Nov 22, a lane change, no owner ruling), when cheap-lints took about 13 s. Its check list has grown; today a ready pass's checks take 3 to 6 min on this PC. `bin/cheap-lints` takes only `[base]` and has no narrow form.

Owner words:
- 2026-10-27 (waiting page item 27, option a; decision lanes-run-no-full-ci-job): a lane runs only the suites its change touches; it never runs a whole CI job locally.
- 12:57 CST Dec 3: "bro why was just the brief barring it though i'd flagged always to mechanically disavow this".
- 13:24 CST Dec 3, on the Sim Manager's pick (a) and its stated loss ("an agent no longer catches a cheap failure before it reports; the ready pass catches it, at the cost of a slot"): "wait an agent should still catch the cheap failure, it's just bad briefs were made no? i'd 100000% bring in ar efuter first please".
- 20:56 CST Dec 2, revised 57a: the builder and test-author role text gains one line: tests read the PR's own base.

## Options
(a) A guard refuses every cheap-lints call from an agent, and the same PR deletes the two agent-file lines. The remedy names the narrow forms an agent may run: its touched test files, and `bin/ci-job <job> --step NAME --scoped --base <the PR's base>` for one check. Gain: rules and guard agree. Lose: an agent no longer catches a cheap failure before it reports; the ready pass catches it later, at the cost of a pass slot.
(b) Keep the agent-file line and refuse only background or chained runs. Gain: agents still catch a cheap fail. Lose: the line still invites the full run, and the guard refuses what the file says to do.
(c) Give the cheap checks a narrow form (only the checks the agent's diff reaches, or only the rows under a measured cost), make the agent files name that form against the PR's base, and have the guard refuse the full form from an agent. Gain: an agent still catches a cheap failure, and the full run is barred. Lose: a build in bin/cheap-lints (or its home) before the guard helps; which rows are "cheap" needs a measure, not a fixed number (the owner's fixed-numbers ruling, 10:27 CST Dec 2).

## The session's lean
Was (a). After the owner's 13:24 words the lean is (c), unless an existing narrow form already does it (for example `bin/ci-job checks --lint --scoped`, or the selector in hooks/mutate_guard.py), in which case the agent files should name that and no new form is built.

Judge: is the owner right that the fault is the instruction (role file and briefs) and that agents should keep a cheap pre-report check? Which existing command gives an agent a cheap, diff-scoped check today, with its measured time on this repo if a record gives one? What is the smallest change that keeps the catch and bars the full run?
