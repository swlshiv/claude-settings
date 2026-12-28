# Strict reads no browser launch in a child's shell commands

- **What.** The rule: A browser is launched with --use-mock-keychain and --password-store=basic. Strict reads JavaScript and Python scripts. A breach that passes the `scripts` group today: a shell script, Makefile recipe, package.json script or `run:` block that runs a Chrome binary without both switches, or runs `playwright screenshot`.
- **Where.** strict group scripts (lint/compliance_probes.py probe_scripts); hooks/guard_browser.py.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** The `scripts` group reads each shell command for the launches that the guard rule `browser-keychain` refuses. A case in `lint/test_compliance_probes.py` shows the breach red.
