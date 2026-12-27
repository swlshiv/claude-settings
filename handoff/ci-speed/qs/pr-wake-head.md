Three gaps cost sessions time after a green run or a merge. This closes them.

- **The wake's merge command works now.** Both wake lines said `run merge N --confirm`. The merge tool refuses that for a lane, because it wants `--head`. Both lines now print the full head of the pull request. A head that was not read is left out, never guessed. The Stop check still reads the old lines that running sessions hold.
- **A refused merge names the step on record.** Rule `merge-confirm-repo` proves a cloud lane by the step it recorded last, and did not say which one that is. A banchi session blamed the wrong thing and left four merged pull requests without their after-merge steps. The refusal now names the recorded step, the branch of the checkout and the command that fixes it. What is refused does not change.
- **A CI watch outlives its folder.** A helper's folder is removed when the helper ends, and the watch then said "CI unknown". It now runs `gh` from a folder that stays, always with the repo named. Without a named repo it says unknown, as before.

Still open, in note `ci-wake-folder-gone`: a merge watch reads main's run in the call's folder.

**Tests:** red before and green after, in the CI wake suite, the platform exit suite and the guard families for lanes and merges, with a planted fault for each new branch of guard code. One flaky case in the platform exit suite is fixed too: it could remove the folder too early.

Rules checked: ci-wait-reads-run-status — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
