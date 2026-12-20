# iOS template and compliance probe still set timeout-minutes

**What.** Decision `hang-stop` removed every time cap from CI. The pin in `lint/test_checks_step_scope.py` reads only `.github/workflows` and `actions/*/action.yml`, so it does not see two files that still set `timeout-minutes`: the iOS starter workflow template, on three jobs, and a compliance-check probe, at 60 minutes. A new iOS app starts from the template, so a session is likely to copy the cap in normal work.

**Where.** `skills/ios-apps/templates/.github/workflows/ios.yml.tmpl` lines 20, 43 and 60. `skills/compliance-check/probes.md` line 130.

**Decision.** `hang-stop`.

**Retire.** Closed when `test_no_workflow_job_step_or_action_step_carries_a_timeout` in `lint/test_checks_step_scope.py` also reads both files and passes, with neither setting `timeout-minutes`. Then delete this debt, citing the commit that removes them.
