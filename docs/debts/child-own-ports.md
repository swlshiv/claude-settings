# Only a reader sees two child checkouts share ports or data

- **What.** The rule: Each checkout has its own ports and data (rule shared-trees-own-ports-data). A breach that passes today: A child test that binds a fixed port or writes a fixed database path outside those files.
- **Where.** hand:own-ports-data.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add test fixtures and data paths to the files the row reads. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 71
