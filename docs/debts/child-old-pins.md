# Strict asks no child why an old version is pinned

- **What.** The rule: Take the newest version that passes its checks, and record why any dependency is pinned older. A breach that passes today: A package.json or requirements.txt holds a two-year-old pin with no reason. Seen on 2026-12-26: home: addon/homeapp-push/tests/requirements.txt:1; home: addon/homeapp-push/tests/requirements.txt:2; mailaudit: package.json:47; mailaudit: package.json:48.
- **Where.** rule verification-newest-that-passes.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** "Each direct dependency that was a major version behind when it was pinned names why, beside the pin or in a record. A pin that only aged since is no gap (decision dependabot-security-only). No dependency file: n/a." A code row would need a registry read, and strict cannot tell a direct pin from a resolved one. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: C14
