Three reviewed lanes in one pull request, because each clashes with the last one in the same file. It replaces 5818 and 5826.

**A child repo says at session start what setup it lacks.** One line names each missing item with its fix: not in the list of child repos, no layout file, no merge settings, a merge that runs no test, a check name that no step has, one of our files pinned to an old commit with no reason given. It prints nothing when all is in place, and says `unknown` when it cannot tell. When the cloud install fails, the session first reads a notice that says so.

**The merge queue row reads more steps.** A step that a scope job narrows, a step that one matrix leg runs, and a step for a push only no longer read as `unknown`. Our own CI template 3a skipped its slow check in silence when a pattern file was missing or broken. Now it runs the check.

**The app rows judge what really happens.**
- `ci checks`: a condition that cannot be read gives `unknown` and names the job. One that is false on every pull request gives a gap.
- `ship path`: a command or a ship tool that cannot be read gives `unknown`, not a pass.
- An iPhone app's project file that cannot be read is named, in place of "no iPhone app".

**Smaller.** Lane lint keeps the failures it already found when its test selector crashes. The exceptions list refuses a grant without quoted words and a time.

**Tried on six child repos**, main's code against this branch, for the probes `ci`, `ios`, `lanecap`, `excel` and `playwright`. Only mailaudit changes: two `unknown` lines of its queue row are gone. No gap turned into a pass. The start line names 1 missing item in banchi and q_max, 2 in ios-adblock and mailaudit, 3 in degen and 4 in home.

Rules checked: strict-run — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
