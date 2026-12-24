# The excel probe grades hidden-starts unknown, as its action is missing

**What.** The `excel` probe grades the shared `hidden-starts` action unknown in every child with an Excel file. `actions/hidden-starts` does not exist in claude-settings, so the probe stops at the folder test: `hidden-starts: unknown - the shared action actions/hidden-starts does not exist yet in claude-settings`. The group's worst score then reads unknown, so the `excel` group cannot be in shape. The sister action `actions/excel-checks` exists. Measured at origin/main e79ef8e91d: `actions/` holds `excel-checks` and no `hidden-starts`.

**Where.** `lint/compliance_probes.py`, `EXCEL_ACTIONS` and the folder test in `probe_excel`. Skill `skills/compliance-check/SKILL.md`, the Excel bullet, says an action that does not exist yet is `unknown`.

**Decision.** `none`.

**Retire.** Closed when `actions/hidden-starts` exists in claude-settings, or the probe stops naming it, and a case in `lint/test_compliance_probes.py` runs the `excel` probe on this repo's own `actions/` folder. No test file yet.
