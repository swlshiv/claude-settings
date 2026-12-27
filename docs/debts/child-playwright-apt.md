# Strict misses spellings of a Playwright install that runs apt

- **What.** The rule: No Playwright install runs apt. A breach that passes today: scripts/setup.mjs runs `execSync('npx playwright install --with-deps')`. Another: tools/setup.py runs ["playwright","install","--with-deps"], or the flag sits on a continued line.
- **Where.** playwright probe (PW_FILE); playwright probe; decision one-browser-setup-no-apt.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add those code files to PW_FILE. Also: Read all code files, join continued lines and accept list-form arguments. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 45, 87
