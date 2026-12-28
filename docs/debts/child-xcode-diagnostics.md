# Strict reads the diagnostics switch in part of a child's Xcode runs

- **What.** The rule: Each xcodebuild test run sets -collect-test-diagnostics never. A breach that passes today: bin/uitest (no extension) or a composite action runs `xcodebuild test` without the flag.
- **Where.** ios probe item test diagnostics.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add action.yml files and shebang scripts to that file list. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 46
