# Strict reads no shared-resources file of a child

- **What.** The rule: A repo's shared-resources declaration names an owner repo, a preflight and valid paths. A breach that passes today: A child's .claude/layout-extras.json declares a shared machine with no preflight, or one whose preflight file is absent, and strict passes it.
- **Where.** lint/check_shared_resources.py; decision shared-resource-owner.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Call layout.shared_resources(root) in probe_layout and report a LayoutError as a finding. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 17
