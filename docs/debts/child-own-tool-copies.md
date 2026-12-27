# Strict misses a renamed copy of a shared tool

- **What.** The rule: A repo keeps no own copy of a shared tool such as screen-check, duo-fold, ios-ship or shoot. Strict names a child script that takes a shared tool's base name. A breach that passes today: the same script under another name, such as tools/pictures.sh, that folds the phone and takes the pictures itself.
- **Where.** strict group design, item `own shared tool` (lint/compliance_probes.py); decisions shared-screen-check, duo-fold-tool; lint/find_copies.py.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Flag a child script that calls the low-level commands each shared tool owns (simctl io, hinge, altool), whatever its name. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 82
