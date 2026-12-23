# The aligned probe reads unknown outside a pull request

**What.** The `aligned` probe needs `BASE_SHA`, the base commit of a pull request. Only a pull request run sets it. Run any other way, the probe exits 2 with `aligned: unknown - BASE_SHA, the base commit of the pull request, is not set`. So a compliance run outside a pull request never reads `aligned` in shape or out. Measured at origin/main e79ef8e91d: `env -u BASE_SHA python3 lint/compliance_probes.py aligned .` printed that line and exited 2.

**Where.** `lint/compliance_probes.py`, `probe_aligned`: the `BASE_SHA` read. The `lines` mode of the same file already takes `--base`. Skill `skills/compliance-check/probes.md`, row `aligned`, says the probe "runs in a pull request".

**Decision.** `child-cites-not-copies` (the `aligned` step runs on `pull_request` runs).

**Retire.** Closed when a local run reads `aligned` from a base the run names, or from the default branch, and a case in `lint/test_compliance_probes.py` runs `aligned` with `BASE_SHA` unset and expects a verdict. No test file yet.
