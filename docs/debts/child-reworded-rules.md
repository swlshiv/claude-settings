# The rule probes miss a shared rule that a child says in other words

- **What.** A recall test of 2026-12-21 planted four defects in a child, and the probes missed them: a retired name in prose, the rule on pushes to main in other words, a rule of its own on drafts, and a workflow that merges by itself.
- **Where.** `lint/compliance_probes.py`, groups `restates`, `supersede` and `words`; the hand rows on child text.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** A hand row asks for each child rule on pushes, drafts and merges beside the shared one, with its quote. The planted texts stand as cases. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: M3
