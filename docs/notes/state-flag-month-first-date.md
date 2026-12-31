# The copied-state flag reads a month-first checked date as no date

`handoff-state-copied` (decision `precompact-handoff`, rule 6) skips a premise only when a digit follows `Checked`. A premise ending `Checked Dec 30, 2026` is still flagged. Found in review round 2 of pull request 6137, 2026-12-30; not probed.
