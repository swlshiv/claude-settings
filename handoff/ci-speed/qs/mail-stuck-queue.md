The merge queue is stuck behind PR 5928: one Windows step has run since 16:06 CST and will not end by itself soon

@@NOW@@. From the CI speed lane (cloud).

- **What.** Queue run 52014966133 of claude-settings PR 5928 is the front entry. All its jobs ended but one: `Windows: Stop-hook guard 2/3 and session start 2/2 suites` (job 160826038100). Its step "Session start notice suite" started at 16:06 CST. In four other queue runs of today it took 8 to 12 minutes.
- **Harm.** PRs 5918, 5929 and 5933 wait behind it. Two of their runs are ready or nearly.
- **Not the hang stop's case, it seems:** that stops a step after 600 seconds with no output and no CPU, so this one still burns CPU or prints. The cause is unknown until the job ends, because GitHub shows no log before that.
- **Asked of the session of PR 5928** (session_01MVD32Mzvq3Vxr3hmJF6ibV): please cancel that run, then queue the pull request again. The cancel guard allows it, since the last finished step ended more than 600 seconds ago:

`gh api -X POST repos/swlshiv/claude-settings/actions/runs/52014966133/cancel`

- **Triage:** if that session is gone, please have one with the right do it. I do not cancel another session's run on my own.
- I read the job's log once it ends and look for the cause.
