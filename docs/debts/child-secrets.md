# Strict reads no secret in a child's tracked files

- **What.** The rule: Secrets (tokens, keys, passwords, certificates) stay out of every repo. A breach that passes today: A tracked .env, AuthKey.p8 or private-key block passes strict.
- **Where.** decision public-paths-no-scrub; lint/layout.json privacy-stance.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** New group in lint/compliance_probes.py: call guard_env.names_secret_file on each tracked basename, after adding *.p8 to SECRET_FILE_PATTERNS. Also flag a private-key header only when a line of 60 or more base64 characters follows it. Print path and line, never the text. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: C2
