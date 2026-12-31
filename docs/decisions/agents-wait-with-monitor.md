# Agents wait with the Monitor tool

## The ruling

Owner, 2026-10-11 and 2026-10-12: the `Monitor` tool, Claude Code's own wait-once tool, is allowed. `settings.json` does not list it under `permissions.deny`. The `waiter` rule in `hooks/guard_stream.py` (`waiter_verdict`) refuses only real waste:

- a loop that pauses, in bash or PowerShell. In bash the pause must be inside the loop: from `do`, or in the test of a `while` or `until`, to `done`. Where the text cannot show that (a function definition, a `case`, PowerShell), a loop word anywhere in the command counts;
- two or more pauses in one command, the sleep-then-poll form;
- one pause of 25 s or more;
- `gh pr checks --watch` in the foreground;
- `gh run watch` in the foreground or the background (`ci-wait-reads-run-status`, CI waits read the run status);
- `timeout /t`, which the ruling did not name.
- a foreground `wait-until` for a time `WAIT_UNTIL_AHEAD` seconds or more away, or for a time that is not a literal (`$VAR`, `$(...)`). A `--timeout` that caps the wait below `WAIT_UNTIL_AHEAD` seconds lifts it. Run it with `run_in_background`.

It allows one `sleep` or `Start-Sleep` under 25 s anywhere in a command, and a background `gh pr checks --watch`. A word inside a quoted string or a heredoc body is not a call. The remedy tells the main session to end its turn when it waits for its own background command. The completion notice wakes the session. The remedy also names `run_in_background`, and the CI-wake notice that follows `gh pr ready`. It does not name Monitor, because the rule refuses a Monitor loop that pauses, against the ruling above (debt `waiter-refuses-monitor`).

Why: the guard once refused Monitor and all short pauses, so an agent that followed the Bash tool's text lost a turn. Almost none of the refusals were real loops. That count is unmeasured: it has no source or re-run command.
Whether Monitor still errors is unmeasured too (notes entry `waiter-monitor-failures-unmeasured`).

Monitor waits for a condition, such as a port or a file. A long command still runs in the background, and the agent waits for its completion notice.

- Own agent: wait for its completion notice. Peer lane: Lane practice, not an owner ruling. The peer sends `mail send --to <addr> --kind inform` only when a branch must hear something that changes its work (rule `parallelism-no-mid-task-talk`), and your doorbell wakes you (decision `session-messages`, "The doorbell: mail wait"). Whether a Monitor loop on a remote ref works live is unmeasured.

Kind: process
Home: hooks/guard_stream.py
