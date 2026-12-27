# Only a reader sees a child rule that belongs to one folder

- **What.** The rule: Folder-only CLAUDE.md sections load by path (rule tokens-folder-rules-load-by-path). A breach that passes today: A long iOS-only section in the child's root CLAUDE.md.
- **Where.** hand:folder-rules.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** None needed: the rule needs a reader. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 76
