# Fix the round 1 findings of lane/queue-row-narrowed

Read common.md, then Part D of fair-rest.md. Round 1 was a FAIL at dbb50e111c135b130d57bb7162bc3a84fb8ce68a. Keep the lane's earlier commits: ab244ead71 (tests), 201079ff28 and dbb50e111c (build).

## Merge main first (the session does this before the test-author starts)

The lane stands on two branches that are now on main (PR 5789 and PR 5810).

## F1, blocks: a step that is plainly for a push only

`lint/compliance_probes.py`, `CiWorkflow.queue_bases`: the check `self.push_only(job, step)` sits inside `if answer is None`, so it runs only when the step's `if:` could not be read. A plain `if: github.event_name == 'push'` on a heavy step reads False, and the item still says `unknown - a step may not run on merge_group`. The same holds for `${{ github.event_name == 'push' }}` and for `... && success()`. Item 17 of the brief asks for exactly the plainly false form, and probes.md already says that such a step is excused when nothing reads its outputs.

- Test-author: extend `test_a_step_for_a_push_only_does_not_hold_the_queue` with the three plain forms. Control: the same step, with an output that the rollup's chain reads, still holds the queue.
- Builder: move the check out of that branch: `if answer is not True and self.push_only(job, step): continue`.

## F2, small: a quoted `exclude` key

`CiWorkflow.matrix_leg_runs` stops only at a line that starts with `exclude:`. Match the key with optional quotes. One case: `"exclude":` drops the only leg that runs the step, and the item must not pass.

## Also in this lane

- merge/merge_lane_lint.py has two job-name scans (near lines 313 and 443) that miss a quoted or commented job key. Use `job_re` of lint/workflow_steps.py there too, as bin/ci-job does now.
- skills/ci-hygiene: the new hand row `ci-queue-narrowing` makes a strict run read `unknown - no reading` in a child until the row is read. That is meant. Say so in one sentence where the row stands, if it does not.

Proof: ChildCi, HandRows, NotRunLines and NoneLaneLint pass. The `ci` probe on the six clones: only a push-only step's line may go, and each such line is named in the report.
