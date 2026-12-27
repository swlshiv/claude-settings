Three things that the merge tool's ready step (`merge N --ready`) said were wrong or missing. Sessions here and in q_max met each of them.

- **A clash with another pull request hid every other check.** The step still stops on the clash, since a joined head has to run again. Now it also names each check that waits, and answers the debt check when that costs nothing. The refusal names every bad row, not only the clash.
- **A count of skipped tests could be nonsense, such as "2466 skipped".** `bin/verdict` counted "N skipped" anywhere in a log, an app's own log line too. Beside a node or Python test summary, it now counts only lines that are a summary.
- **"Also fails on main" could be false.** The step re-ran a failing check on a copy of main that had no packages installed, so the check failed there for that reason. It now runs the install steps above the check first. When an install cannot run, the line says that main was not read.
- **An install step is never served from the saved results** in `bin/ci-job`, since a new copy has no packages.

**Limits:** the real line behind "2466" in q_max is not proven. An install step in another form than the known ones, such as `npm install`, is not run on main's copy. Both debts say so.

**Tests:** 15 cases, red before and green after. In q_max, after `npm ci`, the harness that "also failed on main" passes.

The debts clash-hides-ready-checks, ready-count-reads-wrong and ready-also-fails-false stay until this is on main. A later records pull request deletes them.

Rules checked: lanes-run-no-full-ci-job — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
