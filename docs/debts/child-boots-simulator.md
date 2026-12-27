# Strict reads no simulator that a child boots by itself

- **What.** The rule: A simulator boots only through sim-test, and no repo creates one on the Mac. A breach that passes today: A child Makefile target `run-sim:` that calls `xcrun simctl boot`, which `make run-sim` hides from the guard. Seen on 2026-12-26: iosad-ci Makefile:18; degen-split scripts/native_duo_boot.sh:62.
- **Where.** decision sim-test-is-the-one-boot-path; skills/ios-apps/SKILL.md:92,99.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** skills/compliance-check/probes.md, iOS: "Read each Makefile target and tracked script that boots, creates or tests on a simulator. Each goes through `sim-test`, or refuses to run outside GitHub Actions. Workflow jobs on a GitHub Mac are exempt. Quote each one." A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: C10
