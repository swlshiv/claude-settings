# Strict reads no stale cite in a child's old Markdown

- **What.** The rule: No tracked Markdown line names a file or Python name that is gone (stale-cites-at-merge). A breach that passes today: A child README that cites src/old.py, deleted in a pull request merged before the repo adopted ste-lint. Another: An old child doc cites src/old.py:40 after the file was deleted.
- **Where.** lint/stale_cites.py; actions/ste-lint; actions/ste-lint (stale_cites).
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a strict row that runs stale_cites.py --tree in the child. Also: Run `stale_cites.py --tree` as a strict group. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 6, 49
