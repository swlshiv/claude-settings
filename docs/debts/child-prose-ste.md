# Only a reader grades the plain prose of a child

- **What.** The rule: A child's Markdown has no STE error. A breach that passes today: An old STE error in a child README, under a reading that quotes a run which missed it. Another: Filler-heavy code comments or a .txt help file.
- **Where.** lint/ste_lint.py, actions/ste-lint; hand:child-prose-ste; probe design ui copy.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a strict probe that runs ste_lint --fail-on error over the child's tracked Markdown. Also: Have strict run ste_lint over the child's `*.md` itself. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 29, 73
