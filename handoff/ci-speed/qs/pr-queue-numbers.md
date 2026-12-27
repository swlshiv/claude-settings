The two cuts of the merge queue's test run are measured, and the records say so now.

| Full queue runs, Dec 26, 2026 | Whole run in minutes | Median |
|---|---|---|
| With the first of the two cuts (six runs) | 25.5, 25.4, 23.7, 19.7, 15.6, 20.6 | 22.2 |
| With both (five runs) | 18.2, 19.0, 16.6, 17.4, 18.1 | 18.1 |

- **What did it:** one janitor test took 144 seconds, and six planted faults each ran it again. PR 5922 made one test per part of it. That Windows job fell from 25.1 to 11.4 minutes.
- **No single job is the long one now.** In each of the five runs the longest job led the next by less than a minute, so one more split alone gains nothing.
- Skill `ci-hygiene` gets the lesson in one sentence, so other repos can use it.
- Debt `after-merge-confirm-refused` is closed: PR 5924 did what it asks. Debt `ci-uses-step-hang` gets its true count, three.
- Four new notes hold small findings of this lane.

Only records change.

Rules checked: ci-job-caps — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
Retire-run: after-merge-confirm-refused -- https://github.com/swlshiv/claude-settings/actions/runs/52020479015
