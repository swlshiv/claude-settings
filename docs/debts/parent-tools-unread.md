# Nothing judges bin and actions by the rules a child is judged by

- **What.** The rule: Nothing judges the shared tools in bin/ and actions/ against the rules a child is judged on, so a child inherits their faults. A breach that passes today: bin/screen-check:184 (also 196, 213) runs `command(["sleep", WAIT])` with WAIT = "6" (line 67), and every check passes it. Seen on 2026-12-26: parent: bin/screen-check:184, :196, :213.
- **Where.** lint/compliance_probes.py strict; .github/workflows/checks.yml.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Run each code rule's checker over the whole parent tree, bin/ and actions/ included, in parent CI and in the strict run. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 78
