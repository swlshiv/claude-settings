# No check reads the pin form of actions/pages in a child

**What.** Skill `skills/compliance-check/probes.md` tells a child to add `swlshiv/claude-settings/actions/pages@stable`, and audit item 8 in `skills/ci-hygiene/SKILL.md` allows that pin. No check reads the pin form in a child.

**Where.** `skills/compliance-check/probes.md`, the Git records-page fix (the workflow snippet); `skills/ci-hygiene/SKILL.md`, audit item 8.

**Decision.** `all-jobs-passed-pins-stable` (the one shared action a decision lets pin `@stable`).

**Retire.** Closed when a check reads the pin form of `actions/pages` in each child that carries the snippet. No test file yet.
