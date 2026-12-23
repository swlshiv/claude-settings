# The silent-undo history check does not finish on three child repos

**What.** The compliance `Git` probe runs `check_silent_undo.py --history`. On three child repos the run does not finish. Unmeasured here: the finding comes from the agent's report, and this session did not run the check on any repo. The code explains the cost: `history()` runs `lost_lines` once per merge commit and `reversals` once per first-parent commit, each one or more `git` calls, with no bound on the merge count.

**Where.** `lint/check_silent_undo.py`, `history()`: it reads every first-parent commit and every merge in the range. `skills/compliance-check/probes.md`, row `Git`, runs the `--history` mode.

**Decision.** `silent-undo-check-design` (the silent-undo check and its remedy).

**Retire.** Closed when `--history` finishes on the three child repos within a bounded run, measured and recorded, or when the probe reads a bounded window only. A case in `lint/test_check_silent_undo.py` runs `history()` on a fixture of many merges within a stated bound. No test file yet.
