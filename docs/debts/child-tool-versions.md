# Strict reads no tool version that a child states twice

- **What.** The rule: A repo states each tool version once in its root .tool-versions, and CI and machines match it. A breach that passes today: A child has no .tool-versions and its workflows set different python-version values. Another: A workflow with `python-version: "3.11"` and no record that says why. Seen on 2026-12-26: All four children lack a root .tool-versions but state versions in workflows, e.g. home-912/.github/workflows/checks.yml:108, degen-deploy/.github/workflows/checks.yml:208, mailaudit-duo/.github/workflows/checks.yml:100. home .github/workflows/checks.yml:108, :154, :227 and lane-touched-tests.yml:35 use Python 3.12. No .tool-versions and no record that says why.
- **Where.** lint/check_tool_pins.py; decision tool-pins; decisions tool-pins and ci-pins-newest-interpreter; ci-hygiene step 7.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a strict item that requires a root .tool-versions and equal versions in each workflow. Also: Add a lag item that compares workflow versions with .tool-versions. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 20, 42
