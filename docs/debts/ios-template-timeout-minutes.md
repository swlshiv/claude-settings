# iOS template and compliance probe still set timeout-minutes

**What.** Decision `hang-stop` removed every time cap from CI. The pin in `lint/test_checks_step_scope.py` reads only `.github/workflows` and `actions/*/action.yml`, so it does not see two files that still set `timeout-minutes`: the iOS starter workflow template, on three jobs, and a compliance-check probe, at 60 minutes. A new iOS app starts from the template, so a session is likely to copy the cap in normal work.

**Where.** `skills/ios-apps/templates/.github/workflows/ios.yml.tmpl` lines 20, 43 and 60. `skills/compliance-check/probes.md` line 130.

**Decision.** `hang-stop`.

**Retire.** Delete this debt after both files set no `timeout-minutes`, citing the commit that removes them.
