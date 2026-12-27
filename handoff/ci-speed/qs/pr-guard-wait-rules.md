Two guard rules stop refusing calls that cost nothing.

**The wait rule (`waiter`, 602 refusals in 24 hours on the owner's Mac).**
- A pause counts as looped only when it stands inside the loop. `sleep 8; ...; for b in ...; done` was refused, because any loop word in the command counted. Where the text cannot show which pause a loop runs (a function, a `case` arm, PowerShell), a loop word anywhere still counts.
- The refusal names a way that works: end the turn for the session's own background command, or one pause under 25 seconds. The first remedy it named before was refused by the same rule.
- Not solved: a loop in a Monitor call, which the owner allows, is still refused, because the hook sees that call as Bash. New debt `waiter-refuses-monitor`.

**The long-command rule (`fg-bash-while-bg`).**
- One lone `mail wait` is no background work. A cloud session must keep it running, so nearly each longer foreground call there was refused: 19 of 27 in one session.
- The text of a heredoc is read body by body, so prose and Python source are no longer taken for commands. A body that a shell runs is still read.

One new miss, named in the record: a Node heredoc whose own code line reads `npm test`.

## Test plan

- Red before and green after: the guard families stream and fg-bash-while-bg, with deny controls for nested loops, loops in substitutions and functions, work hidden behind `mail wait`, and heredocs that a shell runs. One case of `hooks/test_precompact_handoff.py` for the reminder that shows again.

Rules checked: agents-wait-with-monitor — no change
Rules checked: session-messages — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
