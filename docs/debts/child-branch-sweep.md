# No strict row asks a child for the branch sweep

- **What.** The owner ruled that each repo's CI calls the one shared action at each push to main. No other repo calls it, and a child with no `branch-sweep` caller passes strict.
- **Where.** `actions/branch-sweep`.
- **Decision.** `cloud-branch-delete` (a workflow deletes the merged and archived branches).
- **Retire.** Strict reads the child's workflows for the caller. A case in `lint/test_compliance_probes.py` shows the breach red.
