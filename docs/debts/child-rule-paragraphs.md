# Strict reads no rule that a child explains in a paragraph

- **What.** The rule: A child's rule text reads one way and explains no rule in a paragraph, and each of its guards has a record that names the mistake. A breach that passes today: A child CLAUDE.md explains one rule in a ten-line paragraph. Seen on 2026-12-26: degen: CLAUDE.md:7; degen: CLAUDE.md:36; degen: CLAUDE.md:40; degen: CLAUDE.md:53; home: CLAUDE.md:33; home: CLAUDE.md:51.
- **Where.** rules speak-rule-reads-one-way, speak-never-explain-in-paragraph, building-guard-needs-mistake-or-grant.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Widen `hand:local-rule-checks`, no new row: "No rule is explained in a paragraph: the rule stands in a few short sentences, and its history and reasons sit in the record it names. Each hook or guard of the repo's own names a record with the mistake and the harm." Leave out the one-way rule. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: C16
