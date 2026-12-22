# The aligned check skips agents/ and most of skills/

**What.** `agents/reviewer.md` copies text of `hold-unsafe-after-round-3` in the paragraphs that open "Rounds." and "Fix verifier.", and cites it there. Probe group `aligned` reads `CLAUDE.md`, `.claude/rules`, `docs/rules`, the root rule files and two skill files (`skills/ci-hygiene/SKILL.md` and `snippets.md`, `CI_SKILL_FILES`), so a record change leaves that copy stale and nothing flags it. At the census, 29 records were cited only from `agents/`, `skills/`, `hooks/`, `lint/` or `output-styles/` Markdown. Measure: round 1 reviewer's census on `17336c1e`; not re-run.

**Where.** `lint/compliance_probes.py`, probe groups `aligned` and `restates`: the rule-file scope (`rule_scope`).

**Decision.** `child-cites-not-copies`.

**Retire.** Not yet built. Owner picks whether `agents/`, `output-styles/` and the other `skills/` Markdown join the scope. Write the test first, red on the current code: a record changes, an `agents/*.md` sentence that cites it stays, the group names that line.
