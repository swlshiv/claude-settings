# No strict row reads a child hook script that running sessions still call

- **What.** A child with its own hooks in `.claude/settings.json` can delete a hook script that a running session still calls, and strict passes it.
- **Where.** `lint/check_hook_stubs.py`.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Strict runs the read on the child, or the table says why the rule does not bind a child. A case in `lint/test_compliance_probes.py` shows the breach red.
