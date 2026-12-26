# Strict counts a shared check that a child narrowed as wired

- **What.** The rule: A child's code-check call passes `base:`, and no shared check is narrowed or made report-only by its `with:` inputs. A breach that passes today: `uses: swlshiv/claude-settings/actions/code-check@stable` with no `with:` block, or ste-lint with `fail: "false"`. Seen on 2026-12-26: Narrowed calls: iosad-218/.github/workflows/checks.yml:170 (zizmor paths); degen-deploy/.github/workflows/checks.yml:235 (ste-lint exclude). No code-check call without base.
- **Where.** ci probe item shared-checks; actions/code-check, ste-lint, zizmor.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Make shared-checks fail a code-check step with no `base` input, and fail a ste-lint or zizmor step that turns off or narrows the check. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 32
