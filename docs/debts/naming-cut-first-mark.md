# A pipe cut names the session's first cut mark

**What.** `_naming_cut` names the first cut mark in the session's run list. A refusal can name the pipe of another run, not the pipe that cut the run at hand.

**Where.** `lint/search_claims.py` (`_naming_cut`, called from `prior_run_gap` and `prior_none_gap`).

**Decision.** `spawn-searches-existing-builds` (the `--prior-work` run that backs a Prior work line).

**Retire.** A case in `lint/test_item_search.py` where two piped runs are cut and the refusal names the pipe of the run it refuses. Red on the current code, green after the fix.
