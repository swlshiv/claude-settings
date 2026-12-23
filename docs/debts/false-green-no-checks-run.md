# The CI watch reads a head with no checks run as green

**What.** The CI watcher printed "CI green on 6f3ca00: no failing jobs" for PR #5427. That head had no `checks` run, only the dynamic run, because the PR conflicts with main. A session that reads the line takes an untested head as passing.

**Where.** `hooks/ci_wake.py`, `verdict(sha, runs)`. It returns the green line when no run is red and none is pending. It does not check that a `checks` run exists.

**Decision.** `ci-wait-reads-run-status` (CI waits read the run status until the run ends).

**Retire.** A head whose only run is the dynamic run gets no green line. The case that shows it is in `hooks/test_ci_wake.py`.

Seen: 2026-12-23 x1
