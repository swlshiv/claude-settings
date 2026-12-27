The Stop hook asks a session to queue a pull request that is ready and green. It asked again for one that stood in the merge queue already: about seven times for one banchi pull request on Dec 26, and it did the same here.

- **The merge call's own output now proves the queue.** When a background `merge N --confirm` wrote that N is queued at the green commit, the hook asks no more, whatever form the call had (a chain, a pipe, a loop).
- **A merge call that names its pull request by a variable or in a loop is followed too** while it runs.
- **Three asks now wait while the handoff check runs after a compaction:** queue this, start the mail watcher, set the title. A guard refuses those acts in that time, so the hook asked for something that could not be done.
- **It still asks** when the queue run was refused, when the head moved, or when the pull request was marked ready again.

**Cost:** nothing when no pull request is owed. Else it reads the last 64 KB of the output files that the session's own merge calls wrote.

**Left open, in debt stop-asks-refused-in-hold:** the reminder to rewrite the handoff does not wait yet.

**Tests:** 35 cases on this part pass, and 43 with the neighbour's. Each fault that the plan names has a planted fault; CI runs them.

**Order:** this holds pull request 5959, which changes the same hook. Its own review covers those commits. This one goes into the queue after 5959 has merged.

Rules checked: ci-wait-reads-run-status — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
