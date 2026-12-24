# iPhone and Mac app tests run in full at milestones

## The ruling

Owner, 2026-10-27 12:07 CDT, roadmap step c95 (decision `ci-cut-in-steps`, step 3, milestone runs): full-scale test runs happen at milestones, not on every merge. It applies to iPhone and Mac app tests from 2026-11-01 18:44 CST (roadmap step tci-5-platform-tested). A batch of an app merges on quick checks. A full Swift run on a GitHub Mac machine tests main at a milestone.

- Incident: waiting page item 133 asked this again. The owner answered "none" at 2026-11-01 18:38 CST ("I thought we agreed most full-scale tests are done at a milestone level"), and triage closed it as already ruled.
- The cadence of milestone runs (a count of app batches, or a milestone the owner names) is not ruled yet.

Cost: the Mac runs only at milestones. A broken batch can sit on main until the next milestone run finds it.

Owner, 2026-12-24 16:04 CST: "ok u have my permission to loosen it up then have it bend to ours". mailaudit's Duo tests follow the milestone rule too. This replaces his 2026-11-08 choice there ("Build a CI path for the Duo tests") for when they run, not that they run on a hosted Mac.

## UI tests in CI

The `slow tests` row of the `ios` probe (`lint/compliance_probes.py` `slow_ui_tests`) reads the ruling for UI tests in CI. A job that runs them is a gap when it can start on a push, a queue run or a pull request with no label. Session picks, 2026-12-24, not owner rulings: a run by hand, on a schedule or behind a named label passes. The owner's words cover full-scale runs at milestones, not where else a UI test may run.

Not read: `paths:` filters, a branch or tag filter of a push, and a step's own `if:`.

Kind: process
Home: skills/ios-apps/SKILL.md
