# Strict reads no child allow list that copies its constant

- **What.** The rule: A guard's or check's allow list points at the constant the code emits (rule building-allow-list-is-the-constant). A breach that passes today: A child test retypes the list of allowed error strings that the product code emits. Another: A child health script catches a failed read and prints OK.
- **Where.** lint/check_landed_dirs.py; rules building-allow-list-is-the-constant, verification-report-unknown-reads.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** The whole-tree copied-lists row would catch list copies; add a hand row for the rest. Also: Add one hand row for the child's own checks and guards. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 64, 93
