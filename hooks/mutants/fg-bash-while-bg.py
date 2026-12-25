"""Mutant rows for rule fg-bash-while-bg (decision mutants-one-file-per-rule).

The last field is a fragment of the one case label that must go red for the kill to count
(mutate_shared.report_verdict)."""

ROWS = [
    ("fg-bash-while-bg: every heredoc body is read as commands once an interpreter is in the call",
     "fg_long_hit(split_segments(strip_heredoc_bodies(raw, shells_only=True, per_body=True)), timeout_ms)",
     "fg_long_hit(split_segments(stripped), timeout_ms)",
     "guard", "a python body with a variable named make, then git diff"),
]
