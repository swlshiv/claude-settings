# Shared part of each brief (read it first)

Repo: swlshiv/claude-settings. Read code from `origin/main` after a fetch. Work only on your lane's branch, in your own worktree.

Why: the owner asked (17:02 and 17:04 CST Dec 24, 2026) for a deep review and fixes of skill `compliance-check`, and for what reaches a child repo by itself: "how much of it jsut comes instantaneously/naturally (which is by far the best way to have child repos invoke us) versus what requires a run of /compliance-check". Two reviews ran, and a second agent challenged each finding. Full findings, by id: `/tmp/claude-0/s/536499221305/scratchpad/qs/comp-items.md` (search for `### <id>`). Each lane fixes the ids its brief names.

Child repos to try a change on, read-only: /home/user/swlshiv/banchi, /home/user/swlshiv/mailaudit, /home/user/home, /home/user/ios-adblock, /home/user/degen, /home/user/q_max. Never write into them.

Rules that bind here:
- A child repo that does things right must pass, and one that breaks a rule must not. A read that cannot run is `unknown`, never a pass.
- The fix goes in the parent. No copy into a child, no new daemon, no work on every tool call.
- Never weaken a test. A test that is wrong is a claim: report it, and re-point it only when this brief names the ruling.
- Two other branches edit nearby code: `screen-text-checker` (PR 5737: the `ui copy` row, lint/ste_lint.py, lint/ui_suffixes.py) and the sibling lanes of this work. Touch only the functions your gaps name, so that the merges stay clean. Never reformat.
- Failure classes for tests: a comment, a quoted value, a flow list, an empty file, a file that is not UTF-8, a path with a space.
- Each check runs through `~/.claude/bin/verdict`. Run independent suites side by side, at most three at a time (the machine has 4 cores).

Commits end with these two lines:
Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
Commit subjects are plain English. Add a `Verified:` line that names the check that ran and its verdict, and for new tests a `Case:` and a `Red-run:` line as `agents/test-author.md` says. Push with `git push origin HEAD:<branch>`. Open no pull request.

Report under 25 lines: per gap, what changed (file and line), the check that proves it, what is unknown.
- A `Red-run: ci-pending: <file>` line names its class or case after the file (`<file> <Class>`) when the file is a unittest file. A suite of `@case` functions (hooks/test_stall_watch_stop.py) ignores the words: CI runs it whole three times per line, about 5 minutes each. So put all red cases of such a file into ONE test commit, and leave no other case of the file red in the commit before it: a parent that is red for any reason fails the proof.
