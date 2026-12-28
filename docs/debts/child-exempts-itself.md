# Strict reads no exclude file that a child wrote for itself

- **What.** The rule: A repo does not exempt itself from a shared check without the owner's grant. A breach that passes today: A child lists its src/ folder in `.code-check.json` exclude and passes `shared-checks`. Seen on 2026-12-26: Unjudged entries: degen .code-check.json has 16 excludes, home 6. Their grants were not checked. Strict does count an `.ste-lint-exclude` entry that hides an app screen file (design item `ui copy`), but not one that hides only documents.
- **Where.** child .code-check.json exclude, .ste-lint-exclude and zizmor.yml ignores.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Have strict list each child exclude entry and fail one that cites no dated grant. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 81
