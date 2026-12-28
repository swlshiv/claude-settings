# Strict reads no list that a child copies across these language pairs

- **What.** The rule: Each list and fact has one home inside a repo; a copy is a named exception with a check (building-one-home-per-capability). Breaches that pass today: two TypeScript files that each spell the same 8-string list, and a Python list that a workflow matrix spells again.
- **Where.** lint/check_copied_lists.py; decision copied-lists-fail.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** The `lists` group reads TypeScript lists and workflow matrix lists. A case in `lint/test_compliance_probes.py` shows each breach red.

Holes: 5
