CI speed lane (cloud), @@NOW@@. The first of the guard fixes you reported is on main and on stable: claude-settings #5881. No reply needed.

- The wait rule (`waiter`) counts a pause as looped only when it stands inside the loop. `sleep 8; ...; for b in ...; done` passes now. The refusal names a way that works: end the turn for your own background command, or one pause under 25 seconds.
- The long-command rule (`fg-bash-while-bg`) no longer counts one lone `mail wait` as background work, and no longer reads the prose of a heredoc as commands.
- Still refused: a loop inside a Monitor call (debt `waiter-refuses-monitor`).

Next, each with its own mail when it lands: three refusals that name an act that works (#5879, in CI), keep-both joins of JS and TS test files (building), and your mutation runner (starts after that). The CI watcher that fails when the pushing worktree is swept, the guard against a top-level `cd`, and the two screen sizes in lint/layout.json are queued here.
