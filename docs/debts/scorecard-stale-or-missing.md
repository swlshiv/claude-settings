# The compliance scorecard is not kept fresh

**What.** The compliance list of 2026-12-21 19:57 CST shows 6 of 7 repos have a compliance scorecard. Nothing re-runs the check that writes it, so the scorecard goes stale. The owner also asked to give the home repo a scorecard. Whether home has one is not checked here. Step `o4` (roadmap branch) sets the one file that the scorecard is written to, `docs/health/compliance.md`.

**Where.** `docs/health/compliance.md` in each checked repo.

**Decision.** `none`.

**Retire.** Closed when a run of the check is wired to re-write the scorecard, and the home repo holds a current scorecard. No test file yet.
