# A Silent undo read that cannot run prints fail in a ready row

**What.** When the clone is shallow, the Silent undo check prints `silent-undo: UNKNOWN: the history is shallow` and exits 1 if the run uses `--strict` or the environment sets `CI`. A ready row then reads fail, not unknown, so a read that could not run looks like a finding. The CI step runs with `--strict`. Measured 2026-12-14 on a depth-1 clone of pull request 4873's branch: `--strict` exit 1, no flag exit 0, `CI=1` exit 1. Claude hit it on that branch's `cheap-lints --diff origin/main` run, which printed `fail Silent undo check`. The same check passed when run directly on the branch.

**Where.** `lint/check_silent_undo.py`, `main` (the exit line `return 1 if (e.problems or a.strict or os.environ.get("CI")) else 0`), and the Silent undo step of `.github/workflows/checks.yml`, which passes `--strict`.

**Decision.** `silent-undo-check-design` (the one home of the check; CI runs it on each pull request with `--strict`).

**Retire.** Closed when a case in `lint/test_check_silent_undo.py` shows that a shallow read on a ready row reads unknown, not fail.
