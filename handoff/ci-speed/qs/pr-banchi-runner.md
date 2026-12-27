The mutation report plants a fault in the changed code and asks which tests catch it. On banchi it said "0 of 10 planted edits caught" for a change that its tests do cover, because the tool started twelve Python suites the wrong way and they were red before any fault.

- **banchi's suites start as banchi starts them.** The runner puts its own Python first on the path and sets `BANCHI_HARNESS=1`, as the Makefile does. The demo photos are checked out for the suite that reads them.
- **Browser specs and script self-tests count as a cover.** banchi's picker prints them now, and the shared check did not know them. They are never run in the report, and they do not count as run in banchi's own summary.
- **Measured on a copy of banchi:** 2 of 2 planted edits caught, and product paths with no known test fell from 86 to 48. The count was taken before two files that hold no test were left out of the new part.

**Order:** banchi's picker had to stop listing the whole T7 suite beside its groups first, or each report would run those checks twice. That is on banchi's main (pull request 1387).

**Tests:** 8 cases red before, green after, in the replay suite and the pick-check suite.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
