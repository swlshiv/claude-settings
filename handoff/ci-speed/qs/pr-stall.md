A checkout that GitHub leaves hanging now ends by itself and is fetched again.

**The fault.** A `run:` step stops on a hang through `bin/hang-shell`. A `uses:` step has no such stop. On Dec 25, 2026 two merge queue runs stood 24 and 28 minutes inside the `git fetch` of `actions/checkout`, with no byte coming in, and every pull request behind them waited until a session cancelled the run by hand. swlshiv/banchi saw the same three times that night.

**Now**
- Each workflow sets git's own silence limit: under 1 byte a second for 600 seconds ends the transfer. `actions/checkout` hands it on to git and tries three times in all. It is no cap on the time of a job or a step.
- The number is the default of decision `hang-stop` for a git read outside a hook. It is not a number that the owner picked. Waiting-page card 1396 asks him for 60 seconds.
- **Child repos:** the `ci` probe lists a workflow that checks out a repository without these two values, and skill ci-hygiene gives the lines to add. The iOS starter has them. swlshiv/banchi set the same two values in its pull request 1344.

**Proof.** A test starts a local server that stops answering: git ends by itself. A second one shows that a slow but living transfer goes on. A check compares each workflow of this repo with the one constant.

**Not measured:** whether a healthy but quiet transfer from GitHub always brings more than 1 byte a second over 600 seconds. The record says so. A stall in another `uses:` step has no stop yet: debt `ci-uses-step-hang`, in pull request 5864.

Rules checked: hang-stop — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
