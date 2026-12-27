# Strict misses spellings of an Apple account id in a child

- **What.** The rule: Apple account IDs never sit in a repo. A breach that passes today: DEVELOPMENT_TEAM=ABCDE12345 in Config.xcconfig, or teamID in ExportOptions.plist.
- **Where.** ios probe `account ids`.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Read every tracked file for DEVELOPMENT_TEAM and teamID. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 83
