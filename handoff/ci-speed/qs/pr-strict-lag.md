The strict compliance check now counts what a child repo's start line lists. Before, a strict pass said nothing about a merge that runs no test, a check name that no step has, or a repo that is missing from the child list. Three texts told the reader to check that second list by hand.

- **Each item is graded by itself,** so an exception row can name one of them.
- **A private repo with its CI off on purpose** keeps "no test on merge" out of the count, and one line says so. The known gap of the `ci` group holds that case. As soon as a workflow runs on pull requests, the item counts.
- **"CI is on" is one fact for the whole repo:** does any tracked workflow have a `pull_request` trigger. Four rows gave it three different inputs.
- **A pinned shared action** needs the owner's grant with its date, time and quoted words to pass strict. The message shows the form. The start line stays quiet about a comment that gives a reason.
- **A check name in `readyChecks`** is read as the merge tool reads it: a bare name counts only in the job `checks`. One shared reader now, in lint/workflow_steps.py.
- **Advice that works:** which test steps the local gate can run, and what `kind` a repo with an iPhone app and web files writes.

The pick to count these items was taken by this session after a refuter said "holds with changes"; its changes are in.

Rules checked: strict-run — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
