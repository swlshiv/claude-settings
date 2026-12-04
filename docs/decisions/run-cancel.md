# A cancel of a moving CI run is refused

## The ruling

Question: may a session cancel a CI run that is still moving, or a run on the default branch? Answer: no. The cancel guard (rule `run-cancel`) refuses the cancel.

Pick: the Mac lane's and the Sim Manager's pick after a refuter consult, not an owner ruling; the owner was told at 02:57 CST Dec 4, 2026 and may overrule.

- The guard refuses a session's cancel when one of these holds:
  - Every job of the run is completed. Nothing is left to cancel.
  - The run is on the default branch. `skills/ci-hygiene/SKILL.md`, step 4, says never cancel a run on the default branch.
  - A job is in progress, and its latest finished job step ended within `HANG_SECONDS_DEFAULT` seconds of the cancel. The guard reads that constant by name from `hooks/_nowindow.py`, the one home of the hang stop (decision `hang-stop`). It copies no value. A job that finished a step inside that window has not yet met the repo's own hang definition.
- Scope: three Bash or PowerShell forms, `gh run cancel <id>`, a `gh api` POST to `.../actions/runs/<id>/cancel`, and the `force-cancel` form. Also the MCP call `mcp__github__actions_run_trigger` with method `cancel_workflow_run`. A label add and a push are not cancels, so the rule does not refuse them.
- The guard makes one REST read of the run's jobs (`actions/runs/<id>/jobs`) per cancel. The response carries each job's branch, steps and finish time, so one read decides.
- A failed read passes. This follows the push guard (rule `ready-pr-push`, ruling `handed-in-push-fourth-way`, 21:17 CST Nov 18). It is part of the same pick, not an owner ruling.
- A typed override from the owner (glossary term `override`, decision `owner-override`) lifts the refusal. The guard refuses or passes. It never asks (decision `guards-never-ask`, the record that guards do not ask).

## Incident, risk and cost

- Incident 1, mailaudit PR 427, run id 47274485039, attempt 1, job `duo-ui`. Times are REST reads in UTC. Job step "flat pass" ran 05:46:25 to 06:49:05 (63 min). The next job step, "close the Duo", began at 06:49:18. A session cancelled the run at 06:49:42. That was 37 s after "flat pass" ended, and 24 s into "close the Duo". The cancel treated a moving job as hung. Harm: about 1 h of reruns.
- Incident 2, mailaudit PR 427. A label add (`pro-ui`) at 08:07:29 started run id 47294812557 at 08:07:32. That run's concurrency group cancelled the older run's job `duo-ui` (attempt 2). That job had finished "flat pass" at 08:06:41 (62 min) and was in "closed pass" when the group cancelled it at 08:07:46. Harm: about 1 h of reruns. No session cancelled this run, so the guard does not catch it. Its cause is a `labeled` event in a concurrency group. `skills/ci-hygiene/SKILL.md` step 4 and a compliance probe carry the fix.
- Risk kind: named incident, two incidents on one repo. Unmeasured: how often a session cancels a moving run outside these two.
- Cost: one REST read per cancel act the guard sees. No other call reads anything. No log, timer, watcher or file is written. The cost test is `runc_cost_case` in `tests/guard/s43883-run-cancel.py`. It counts the gh calls in `RUNC_COUNT` and pins one per cancel. Time per read is unmeasured on Mac and cloud.
- `HANG_SECONDS_DEFAULT` has no row in `hooks/limits.json`. The guard adds none.

## Unguarded

- A cancel in the middle of a long job step passes. The rule reads the latest finished job step's end, not how long the current step has run. A job step that has run 2 h passes when the step before it ended 2 h before the cancel. The test "Unguarded gap" pins this as allowed in `tests/guard/s43883-run-cancel.py`.
- A green-run range design (each step's range measured on recent green runs) comes back only after an incident of that shape.
- A label add or a push that starts a run in the same concurrency group (incident 2).
- A cancel made outside the session, by a person in the GitHub page or by another tool. The guard sees only the session's own calls.
- A failed read passes, so a moving run can be cancelled while the read fails.

Kind: build
Plan: docs/decisions/run-cancel.md#the-ruling (all)
Home: hooks/guard_run_cancel.py
