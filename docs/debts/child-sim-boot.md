# No strict row reads how a child boots a phone simulator in CI

- **What.** Skill `ios-apps` asks that a child's workflow boots a phone on a GitHub Mac through `actions/sim-boot`. No strict item reads this, so a child script that creates its own simulator passes.
- **Where.** `skills/ios-apps/ci.md`; `actions/sim-boot`.
- **Decision.** `iphone-runs-in-two-places` (an iPhone build or test runs on the Mac or on a GitHub Mac).
- **Retire.** A strict item reads the child's workflows and scripts for a simulator create of its own. A case in `lint/test_compliance_probes.py` shows the breach red.
