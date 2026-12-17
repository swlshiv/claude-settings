# A bare none passes over a run that printed hits

**What.** `prior_none_gap` never reads the hit count of a `--prior-work` run. A bare `none found for <words>` passes over a run that printed one or more hits.

**Where.** `lint/search_claims.py`, `prior_none_gap` (line 1015 on main e78032d60a). The allow pin is in `tests/guard/s40805-role-model.py`: the case titled "prior-work: a builder spawn whose none found for prune is allowed when its brief has one root and its --prior-work run holds prune", line 2304 on that main, on the `run-full` transcript, which prints `1 hits`.

**Decision.** `spawn-searches-existing-builds` (a build spawn names the prior work it searched, and its none check).

**Open.** The owner has not ruled whether to refuse this none. This debt does not decide it. The ruling in that decision (2026-12-12 16:47 CST) covers only a run that showed part of its hits (`showing K of N`).

**Retire.** No runnable check yet, so the close is held. After the owner rules: if he rules refuse, a case in PriorWorkTests in lint/test_item_search.py goes red on the current code and green after the fix, and the pin at line 2304 flips to deny. If he rules allow, the pin stays and this debt closes on his ruling.

Seen: 2026-12-17 x1
