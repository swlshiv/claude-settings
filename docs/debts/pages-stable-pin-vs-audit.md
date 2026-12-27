# No check reads the pin form of actions/pages in a child

**What.** Skill `skills/compliance-check/probes.md` tells a child to add `swlshiv/claude-settings/actions/pages@stable`, and audit item 8 in `skills/ci-hygiene/SKILL.md` allows that pin. No check reads the pin form in a child.

**Where.** `skills/compliance-check/probes.md`, the Git records-page fix (the workflow snippet); `skills/ci-hygiene/SKILL.md`, audit item 8.

**Decision.** `action-pins-follow-sessions` (child repos pin every claude-settings action at `@stable`), and `all-jobs-passed-pins-stable`.

**Retire.** Closed when a check reads the pin form of `actions/pages` in each child that carries the snippet. No test file yet.
