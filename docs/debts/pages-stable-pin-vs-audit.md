# The compliance steps pin actions/pages at @stable, which audit item 8 refuses

**What.** Skill `skills/compliance-check/probes.md` tells a child to add `swlshiv/claude-settings/actions/pages@stable`. Item 8 of the audit in `skills/ci-hygiene/SKILL.md` asks for a full 40-character SHA on every `uses:`, and allows `@stable` only for `all-jobs-passed`. So a child that follows the probes.md step fails item 8. Measured by reading both files at origin/main e79ef8e91d; no audit was run.

**Where.** `skills/compliance-check/probes.md`, the Git records-page fix (the workflow snippet); `skills/ci-hygiene/SKILL.md`, audit item 8.

**Decision.** `all-jobs-passed-pins-stable` (the one shared action a decision lets pin `@stable`).

**Retire.** Closed when the probes.md snippet and audit item 8 name the same pin form for `actions/pages`, and a check reads that form in each child that carries the snippet. No test file yet.
