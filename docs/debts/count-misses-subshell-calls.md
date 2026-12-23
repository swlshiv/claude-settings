# The hand-off count misses a call inside a substitution or subshell

- **What.** `count_handoffs.py` does not count a commit, push or GitHub call written as `s=$(gh api ...)`, `echo "$(gh pr view 1)"`, `(cd r && git push)` or `(git push)`, so a role's share of those calls reads low.
- **State.** Measured by the round 1 reviewer on 2026-12-22, over 60 transcripts (24542 Bash calls): at most 190 GitHub calls missed against 6434 counted, and at most 7 commit or push calls against 2171.
- **Where.** `skills/project-ops/scripts/count_handoffs.py`, its command patterns. `guard_core.inner_commands` may be a home to reuse (not checked).
- **Decision.** `session-tiers` (Delegation duties).
- **Retire.** A case in `skills/project-ops/tests/test_count_handoffs.py` that counts each of the four forms passes. The closing PR cites the run with `Retire-run:`.
