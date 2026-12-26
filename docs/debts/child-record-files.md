# Only a reader sees two records in one child file

- **What.** The rule: Records are one file each, one folder per kind (rule git-record-own-file-per-kind). A breach that passes today: A single docs/decisions.md that holds many records.
- **Where.** hand:record-files.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Have the layout probe fail a multi-record file. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 75
