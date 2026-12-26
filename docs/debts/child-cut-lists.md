# No strict row reads a list cut by hand in a child

- **What.** A child tool that prints part of a list hides the rest, and no strict row reads it.
- **Where.** `lint/check_cut_lists.py`.
- **Decision.** `cut-lists-end-with-total` (a cut list ends with its total).
- **Retire.** Strict reads the child's cut lists, or the table says why the rule does not bind a child. A case in `lint/test_compliance_probes.py` shows the breach red.
