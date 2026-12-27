# Lane `lane/compliance-leftovers`, fixes of round 1 (FAIL at 210e31a453d2daa03a113d32beddf8c1ceb5fbec)

Read briefs/common.md and briefs/rows-leftovers.md first. Keep the lane's commits and build on that head.

**F1 (blocks): a private repo with its CI on reads "known gap" on `queue-ready`.** `ci_items` in lint/compliance_probes.py gives the known gap when `ci_waiting` is true (private, `requiredChecks` "none"). It never looks at the `pull_request` trigger. So a private repo whose workflow runs on `pull_request` and has no `merge_group` trigger went from a gap (exit 1) to a known gap (exit 0), and decision strict-run says that this never happens. Point 6 of rows-leftovers.md: a private repo with CI on keeps its gap.
Fix: the known gap only when `pull_request` is not among the events AND `ci_waiting` is true. Look at the `pull-request` item and at `ios: ci checks`: all three use one test, in one place. The test-author re-points the case "a private repo with no required check waits" to a workflow with no `pull_request` trigger, and adds "private, none, with `pull_request`" as a gap.

**F2: stale sentences.** The module docstring still says that a `pinned: <reason>` comment needs at least four words (one is enough now). The `ci` part of the docstring and the debt docs/debts/private-no-ci-passes-compliance.md name the private known gap for `pull-request` and `edited-tests` only: add `queue-ready` and `ios: ci checks`. `CI_OUTPUT_READ` was put between a comment about `if:` forms and `CI_IF_FORM`, so that comment now heads the wrong constant: move it.

**F3: a second reader of what bin/ci-job cannot run.** `lag_ci_job_runs` says that ci-job is a script with no import. That is false: `importlib` with `SourceFileLoader` loads it in 0.1 s. Its own `condition` and `expand` are the readers that the brief asked for. The copy also differs: ci-job reads `if: needs.changes.outputs.tests != 'false'` as unreadable, and `lag_ci_job_runs` counts that step as one it can run. Use ci-job's own readers through one loader (look first for a loader of bin/ci-job that a test or tool already has, and use that one), only when a repo has the item, so the start line pays nothing in a repo without it. Give the measured time.

**F4: the advice bars more than ci-job does.** The line says to name a step with no `matrix`, `strategy` or `needs` value. ci-job runs a step whose `if:` reads `needs.scope.outputs`, and most test steps in home and ios-adblock have such an `if:`. Say that the step's `env` and script take no `matrix`, `strategy` or `needs` value.

One question to answer in the report, not to build: q_max's only test step that `lag` counts as one it can run is "Probe — the races PGlite cannot run". Does ci-job really run it here, or does it need the Postgres service? If ci-job cannot run it, the item for q_max must say so.

Prove it on the six child clones (read-only, their origin/main): the probes `ci`, `ios` and `lag`, 210e31a453 against the new head, and list each line that changes.
