# Strict misses a child's own copy of a shared tool

- **What.** The rule: A repo keeps no own copy of a shared tool such as screen-check, duo-fold, ios-ship or shoot. A breach that passes today: A child tools/screen-check.sh written its own way does the same job. Seen on 2026-12-26: home-912/tools/screen-check.sh (own copy, 594 lines); mailaudit-duo/scripts/screen-check.sh:344-345 (own hinge fold, not bin/duo-fold).
- **Where.** decisions shared-screen-check, duo-fold-tool; lint/find_copies.py.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a strict item that flags child scripts that call the low-level commands each shared tool owns (simctl io, hinge, altool). A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 82
