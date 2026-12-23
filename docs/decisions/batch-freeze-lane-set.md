# A batch's lane set freezes when its build starts

## The ruling

The session that builds a batch freezes its lane set when the build starts.

State: live for the batches that still form (decision `session-tiers`). The record governs a batch's lane set until the batch locks (owner, 2026-12-13 21:44 CST, decision `session-tiers`).

- A release or a drop that arrives after the build starts goes to the next batch. It never causes a rebuild. The one change after the freeze is the drop of a red run's blamed lane.
- The next batch builds and runs on top of the batch in CI. A drop changes the running batch's head, so the next batch is built on the new head before that merge.
- A red run drops the one lane that blame names (one search per lane merge commit, pull request 2358), and any lane that depends on it, as step 8 already said. A lane red on form is dropped the same way, with no fix-and-re-merge. CI restarts at once. No lane that stays is linted again. Each lane was linted at hand-off and once at the join, before the build, and the batch head once, before the merge.
- Carve-out (owner, 2026-11-13 21:52 CST, ruling `own-rolling-combine-train`, the combine-train ruling): batches keep folding, even if they did run their lints, until they lock, which replaces the end point of CI finishing on main (the owner's example named batches 3 and 4 and said "maybe not batch 2"; "behind the one next in line" is the consultant's reading, open). So the lines above that say "never causes a rebuild" and "no lane that stays is linted again" do not hold for those batches before their lock. Decision `session-tiers` (the session roles decision), bullet "Rolling combine train", holds the carve-out and the lock. Not built.
- The batch is built as a draft. The integration PR goes ready, with no rebuild between. With a merge-queue rule on main it enters the merge queue (decision `merge-needs-current-base`, plan `merge-queue-trial-day`), and only a green run of the live head counts as its proof. With none (owner, 2026-12-14 00:53 CST), it merges on whichever proof of its head arrives first: a green `all-jobs-passed` rollup, or a batch-head lane-lint PASS (decision `draft-until-reviewed`). A draft run skips every heavy job, so a draft batch is never rebuilt only to close it.

Where it lives: step 8 (Batch lanes) of skill `ci-hygiene`, the one home for this. No second copy.

Why: batch 66 merged nothing in 5.5 hours (Nov 8, 14:50-20:20 CST). Runner 8 rebuilt it 6 or more times (66 through 66l) whenever a late release, hold or drop arrived mid-build. Each build with its suites took about 10 minutes. It also linted every lane again after each red, about 14 minutes per lane lint (n=4). It never built on top of the batch in CI. These figures come from runner 8's report, relayed in the coordinator's brief. They are unmeasured by the session that wrote this record, which did not re-read the batch's runs.

Sources: owner, 2026-11-08 20:24 CST: "get the fix asap so we can lift asap". Owner, 2026-11-08 20:31 CST: "this fix needs to be mechanized". Both are quoted in the coordinator's brief for this lane. The four rules above are the coordinator's wording of the fix, from that brief.

Tool check: the merge tool has no `--batch-build` or `--batch-drop` (its usage names no batch to open or build; `merge/test_merge.py` pins both as unknown flags). What the code checks: `take_out` refuses to take a batch's integration PR out of the merge queue while its frozen block holds its lanes. `parse_freeze` refuses a block that lists a lane twice or holds a line it cannot read, and it reads `Blamed:`. `is_integration_pr` reads a body that `parse_freeze` cannot read as a lane PR, so nothing is refused there. `combine_train.py --build` prints the block (`freeze_lines`), and the session writes it into the PR body. No code refuses a `Lane:` or `Dropped:` line changed after the build, and no code checks that only blamed lanes drop. The rest of the freeze rule rests on the session that builds the batch following this record.

## One-time exceptions

- Owner, 2026-11-11 15:47 CST, in the batch runner's chat: "fold #2552, #2563 and #2597 (if it's released) into batch 82 as a one-time exception to batch-freeze-lane-set, rebuild under a new batch name, and re-run its local checks. #1099 waits for the next batch." Process-only, one time. The rebuilt batch is 82c. It holds pull requests 2588, 2593, 2594, 2552, 2563 and 2597. Pull request 2597 was released at 15:48 CST (coordinator, 2026-11-11 15:48 CST). This exception changes no rule above.

Kind: process
Home: skills/ci-hygiene/SKILL.md
