# Strict reads no CI step that a failed scope job turns off

- **What.** The rule: A CI step's scope `if:` also runs on non-PR events, and a failed detect job runs the check (skip only on an exact 'false'). A breach that passes today: A test step with `if: needs.scope.outputs.code == 'true'`: the push run and the daily run skip the suite. Seen on 2026-12-26: Step `if:` with no event guard: iosad-218/.github/workflows/checks.yml:55, degen-deploy/.github/workflows/checks.yml:267. No proven skipped suite: both scope jobs default the flag to true.
- **Where.** ci-hygiene steps 3, 16 and 19.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Have the ci probe evaluate step `if:` lines for push and schedule runs, and for a failed scope job. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 38
