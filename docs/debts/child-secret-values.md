# Strict reads no token or password in the text of a child's file

- **What.** The rule: Secrets (tokens, keys, passwords, certificates) stay out of every repo. Strict reads secret file names and private keys with a body. A breach that passes today: a tracked config.py that spells a live API token or password as a string.
- **Where.** strict group secrets (lint/compliance_probes.py probe_secrets); `SECRET_SHAPES` in skills/waiting-page/export_page.py.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** The `secrets` group reads each tracked file's text with `SECRET_SHAPES` and prints path and line, never the text. A case in `lint/test_compliance_probes.py` shows the breach red.
