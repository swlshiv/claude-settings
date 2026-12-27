# Lane `lane/guard-wait-rules`: the wait rule and the long-command rule stop refusing calls that cost nothing

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: origin/main. The evidence and the case lists: briefs/guard-plan-A.md and briefs/guard-plan-E.md, plan and refuter. Where they differ, the refuter wins, and this brief wins over both. Real refused lines: briefs/guard-friction-lines.md.

Why: agents and sessions lose calls to refusals of short, harmless commands (602 refusals of `waiter` in 24 hours on the owner's Mac). No owner ruling changes. The owner allowed Monitor (2026-10-11, 2026-10-12, decision agents-wait-with-monitor).

**1. `waiter` (hooks/guard_stream.py, waiter_verdict).**
- Measure first what payload a Monitor call brings to the hook (hooks/guard_core.py SHELL_TOOLS, the matcher in settings.json, the transcript of agent a4c993e3d474e6156 at 02:50:56Z Dec 25, 2026). A Monitor call with a loop that pauses must pass, since the owner allowed it. If no field tells Monitor from Bash, say so and stop this point: change nothing on a guess.
- A pause counts as looped only inside a loop. `do` opens and `done` closes; the test part of `while` and `until`, up to its `do`, is inside. A PowerShell loop keeps today's verdict. When the command defines a function, keep today's whole-command flag. Keep the source lines that a mutant row matches, or move that row with them.
- Refusal text: it names Monitor again; for a short pause it says one `sleep` under 25 s, or a literal time or a `--timeout` under 25 for `wait-until`; it says to end the turn for the session's own background command (main session). Build no `wait-output` and no `wait-run`.
- Red cases: plan A's list, and the refuter's deny controls (`time for ...`, `! while ...`, an inner `for` in a subshell, in `$(...)`, in `x=$(...)` and in a `case` arm; `f(){ ls; sleep 10; }; while ! f; do :; done`; the same with a `for`).

**2. `fg-bash-while-bg` (hooks/guard_stream.py background_work_running, hooks/guard.py about line 1849).**
- One lone `mail wait` command is no background work, for both callers and with no keyword. "Lone" means that the whole background command is one `mail wait` call, with its plain options (`--also repo/<name>` too), and no pipe, chain or substitution. Item 18 of decision precompact-handoff gets one sentence for the reminder that now shows.
- The long-command test reads heredoc bodies per body (`strip_heredoc_bodies(raw, shells_only=True, per_body=True)`), so prose and Python in a body are not commands. A body that a shell runs stays in view. Change nothing inside hooks/guard_core.py.
- Red cases: plan E's list, plus the plain `--also` form as a pass. Name the one new miss in the record: `node - <<E` whose own code line is `npm test`.
- Texts: decisions fg-bash-while-bg and session-messages, debt heredoc-written-run-false-alarm (narrow it to the commit and body-file forms that stay), skills/waiting-page/reference/routing-and-sessions.md about line 77.

Not here: `merge --role` and `merge --review-record` in the foreground, and quoted substitutions that name a test file.
