The mutation report plants small faults in the changed lines and says which tests catch them. For banchi's own scripts it said "no suite reaches it", as if nobody had written a test. That was false: those scripts have self-tests, but the report does not run them.

- **The report now says what is true:** `not scored: scripts/browser-scope.py:12 (its suites are pick_only)`. Those lines leave the "untested" list, which now holds only lines that no test reaches.
- **The same for a file that only another part's tests reach,** such as one file of ios-adblock.
- **The summary on the pull request shows these lines too.** A report with nothing to score still ends red, as before.

**Judged on the child repos:** banchi, 61 of 254 Python files and 34 of 136 app files change their text, each rightly. ios-adblock, one file. mailaudit, home and q_max, none. degen was not judged.

**Why the self-tests are not simply run:** they need packages that this part does not install, one took 90 s and failed for that reason, and banchi's merge waits for this job.

**Left over:** banchi's own `scripts/docs_audit/selftest_*.py` files still count as product code, so faults are planted in them. Whether the report gives a right answer on banchi's pull request 1392 was not tried.

**Cost:** none. No new process, file or test run.

**Tests:** the replay, summary and shared cases pass. Three planted faults each turn a case red.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
