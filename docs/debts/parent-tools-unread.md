# Our own tree is judged by the groups, not by the whole strict run

- **What.** The rule: Nothing judges the shared tools in bin/ and actions/ against the rules a child is judged on, so a child inherits their faults. The part that went: the `parent` run of `lint/compliance_probes.py`, a step of checks.yml, judges our tree, bin/ and actions/ included, by each group it takes. The part still open: CI runs no strict run on our tree (copies, agents, hand rows), and the groups and items that `PARENT_SKIPS` and `PARENT_ITEM_SKIPS` name are not judged. A breach that passes today: bin/screen-check:184 (also 196, 213) runs `command(["sleep", WAIT])` with WAIT = "6" (line 67). `lint/find_time_pinned.py` lists it, but CI fails only on a line that a branch adds, and no group of the parent run reads it.
- **Where.** lint/compliance_probes.py strict and parent; .github/workflows/checks.yml.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Run each code rule's checker over the whole parent tree in parent CI, through a new group of `GROUPS` or a strict run of the parent. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 78
