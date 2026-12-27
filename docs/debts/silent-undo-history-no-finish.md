# The silent-undo history check does not finish, and holds memory

**What.** The compliance `Git` probe runs `check_silent_undo.py --history`. On three child repos the run does not finish. Unmeasured here for the child repos: the finding comes from the agent's report, and this session did not run the check on any repo. The code explains the cost, checked by me at origin/main 0082ccedb56. `history()` reads the whole first-parent line through `first_parent()`, with no limit, and holds every commit in one list. The `--window` value only bounds how far `reversals()` looks past each commit. The merge loop reads every merge in `rev-list --merges`, whatever the window. So memory and time grow with the history, not with the window. The Banchi session's measure, unchecked by me: `--history` on the banchi repo held 1.8 GB after 14 minutes (01:55 to 02:10 CST Dec 24 2026), and was stopped.

**Where.** `lint/check_silent_undo.py`, `history()` and `first_parent()`; the `--window` option is read in `main`. `skills/compliance-check/probes.md`, row `Git`, runs the `--history` mode.

**Decision.** `silent-undo-check-design` (the silent-undo check and its remedy).

**Retire.** Closed when `--history` finishes on the three child repos within a bounded run, measured and recorded, or when the walk itself reads only the window, with commits streamed rather than held. Fix idea: bound the walk by the window, or stream the commits. A case in `lint/test_check_silent_undo.py` runs `history()` on a fixture of many merges within a stated bound. No test file yet.

Seen: 2026-12-24 x2
