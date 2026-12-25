# The ci probe accepts a private repo with no CI as a known gap

**What.** A private child with `merge.requiredChecks` "none" gets `known gap - waits for compliance: private repo, no required check` for `pull-request`, `queue-ready`, `edited-tests` and `ios: ci checks`. Each of them but `edited-tests` also needs that nothing runs on a pull request. A known gap is not a gap, so the `ci` probe exits 0 and the group passes. A child with no workflow file gets `n/a` and passes too. The decision says hosted CI in a private repo comes only once the repo is brought to compliance. Owner, 2026-12-22 23:34 CST: compliance means full alignment with claude-settings and a pass of a strict run of `compliance-check` and `ci-hygiene`. So the probe may accept a wait that the strict run never ends. Whether a strict `ci-hygiene` run fails a repo with no CI: unchecked.

**Where.** `lint/compliance_probes.py`, `ci_waiting`, `ci_off` and `ci_items` (the `pull-request` and `queue-ready` items), `ci_edited_tests` (`edited-tests`), the `ios: ci checks` item; `probe_ci` (the `n/a` return when no workflow is tracked). Skill `skills/compliance-check/probes.md`, row `CI`, says the items "pass, or wait for compliance".

**Decision.** `private-repos-no-ci` (a private repo gets no hosted CI until it is brought to compliance). Related open debt: `private-repo-queue-clash`, the owner's ruling on whether private repos join the merge queue.

**Retire.** Closed when the owner rules how a private repo without CI reads in the `ci` probe, and the ruling is in the decision. Then a case in `lint/test_compliance_probes.py` expects that grade. No test file yet.
