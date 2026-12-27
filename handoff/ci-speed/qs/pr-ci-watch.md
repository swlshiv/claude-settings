After `cd <clone> && merge 220 --ready`, the CI watcher looked for pull request 220 in the session's own folder, not in the clone. In a cloud session, whose folder is no repository, the session was woken with "unknown" and never got the run's verdict: four times on Dec 24. In a session that stands in another repository, it would have reported the wrong pull request.

- **The watcher reads the folder that the call runs in.** That holds for `merge N --ready`, `merge N --confirm` and `gh pr ready N`, after a `cd` alone, in a chain (`git fetch && cd <clone> && merge N --ready`), after a background command, and in parentheses.
- **`merge -C <folder> N --confirm`** is read too. Only `--ready` was before.
- **When the folder cannot be told**, such as `cd "$X"` with an unset `X` or a `cd` that may not have run, it keeps the session's folder, as today.
- **`(merge N --ready)`** starts a watch. It started none, because the closing parenthesis stuck to the flag.
- **The suite takes a case name.** `python3 hooks/test_ci_wake.py <case>` runs one case, so an agent can prove its own change. The guard refused that file to agents until now, because it only ran whole.

Cost: one pass over the line, 0.15 s for a line of 4000 commands. A command that starts no watch loads nothing more than before.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
