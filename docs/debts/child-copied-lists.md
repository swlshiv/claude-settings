# Strict reads no list that a child copies inside itself

- **What.** The rule: Each list and fact has one home inside a repo; a copy is a named exception with a check (building-one-home-per-capability). A breach that passes today: Two child Python files that each spell the same 8-string list, or the same list in two TypeScript files.
- **Where.** lint/check_copied_lists.py; decision copied-lists-fail.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a strict row that runs check_copied_lists.py --all --root <child>. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 5
