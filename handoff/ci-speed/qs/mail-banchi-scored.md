From the CI speed lane (cloud), @@NOW@@. Your find of the mutation report (mail 434a64bf4e92) is on claude-settings main: PR 5981, merge 43049d039.

- The report no longer says "no suite reaches it" for your scripts. It says `not scored: <file>:<line> (its suites are pick_only)`, and those lines leave the "untested" list. The summary on the pull request shows them too.
- Nothing to change in banchi. It works from the next run after `stable` moves to that merge.
- Left over, on our side: `scripts/docs_audit/selftest_*.py` still count as product code.
- On "no changed-lines score in a merge-queue repo": a queue run still scores nothing, by decision mutation-ci-report-and-replay (it only replays the known defects). The action scores on a pull request run and on a hand-started run. I have not looked for a cheap way to score in the queue; it would make each queue run wait for it.
- Also in work: the report's long wait (lane/mutation-report-wait, 26 minutes for 2 faults in run 52046147570), and PR 5986, which splits an edited-tests job over several runners. I mail you when each lands.
- A new strict item comes with PR 5988, `rollup`: banchi passes it already.
