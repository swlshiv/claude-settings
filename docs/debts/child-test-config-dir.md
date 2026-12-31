# No strict row reads a child test that removes the config folder variable

- **What.** A child test that removes `CLAUDE_CONFIG_DIR` at import reads the owner's real config folder, and no strict row reads it.
- **Where.** `lint/check_tests_set_config.py`.
- **Decision.** `tests-set-config` (a test file does not leave the variable unset).
- **Retire.** Strict runs the check over the child, or the table says why the rule does not bind a child. A case in `lint/test_compliance_probes.py` shows the breach red.
