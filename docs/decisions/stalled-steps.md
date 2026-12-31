# Stalled steps

## The question

How does a roadmap step's shown state stay true? Owner, 2026-11-06 11:39 CST: "how can something be measured as doing and be a lie? … it needs to be somehow brought to the forefront mechanically so it can either be resumed or continued on or shown as paused."

A step also stayed `doing` after its pull request merged, and a merge alone does not prove that a step is finished.

## The ruling

### Each pull request says done or what is left

Owner, 2026-12-30 19:10 CST, waiting-page item 1467, option e: "The brief carries the exact line, a pull request without it is refused, the next page save closes the step or files the rest, and agents judge today's backlog once." Accepted loss: "A wrong done that the reviewer misses closes a step, and a step shows doing only once its pull request is open." The build plan is `docs/plans/steps-say-what-is-left.md`. Built: the line reader (`skills/roadmap/step_line.py`), `settle` in `skills/roadmap/build.py`, the export commit that calls it (`commit_copies` in `skills/waiting-page/export_page.py`), the refusal (`refuse` in `skills/roadmap/step_line.py`), and the line in the lane brief, the pull request template and the reviewer's checks, and `doing` read from open pulls (`read_doing` in `skills/roadmap/build.py`). The rest is not built.

**The line.** A pull request body holds one or more of these lines. The lane brief prints the exact `Step: <id>` to use.

| Line | The step after the merge reads |
|---|---|
| `Step: <id> done: <check that proves it>` | `done` |
| `Step: <id> done: <check> covers #N` | `done`, the wait that pull request N left included |
| `Step: <id> left <session, owner or trial>: <what remains>` | `blocked`, with that text |
| `Step: none: <why>` | no step changes |
| `Step: none: <id> in <owner>/<repo>` | no step changes here: the step is another repo's and closes by hand there |

The word after `left` says who holds the rest. A `left session` step also stays on the ready list, so a session can start it. The newest `left` line is the whole remainder. These body lines replace the `Step:` commit trailer when the close is built.

**The refusal.** `merge N --ready` refuses:

- a missing or malformed line, a line with a bullet, bold or a backtick before `Step:` included;
- an id that names no step;
- `none` on a `lane/` branch, save `Step: none: <id> in <owner>/<repo>` where that is not this repo;
- `none` where a step's `pr` field names the pull request;
- `done` on a step with an open part in its `parts` list;
- `done` without `covers #N`, where pull request N left the step's wait.

A roadmap that cannot be read prints unknown and refuses nothing. A repo with no roadmap has no check. A pull request that combines lanes carries their lines. The reviewer compares each line with the step's text and its done check. A false `done` is a finding.

**The close.** The page writer's next export commit files each merged line on its step. No CI job writes a step: the roadmap has one writer (decision `session-tiers`). A `done` line sets `done` and writes `Done check green on main: #N` on the step. A feel step that owes a device trial does not close on it: it reads `blocked` until the trial (decision `feel-fix-waits-device-check`). A `left` line sets the status above. The page writer closes a `blocked` step when the owner's answer or the trial result finishes it. A step with `parts` closes when three things are true: every part is done, at least one of the parts is done through this close, and the step holds no wait. A `left` line beats a `done` line for the same step in the same body, and a body with a malformed line closes no step. A merged pull request with no valid line closes nothing and is listed. A failed GitHub read changes nothing, and the next run reads the same pull requests again. A step of another repo closes by hand.

**Doing.** A step reads `doing` while an open pull request has a `Step:` line for it. No step file stores it, and a stored `doing` with no such pull request reads `todo`. A lease or a session tag alone does not make a step read `doing`.

**The backlog.** After the close is built, agents judge each `doing` step once: done, or what is left. A second agent tries to refute each `done`.

### Stalled steps and items

- Nobody types a step's `doing` status. It comes from open pull requests (see Doing, above). GitHub Issues play no part. Ruling: owner 2026-11-11 16:44 CST, "agreed on p". p′ is the refuter's revised plan, in restart plan commit 69fb75f.
- Triage closes the stale drafts on build.py's upkeep list (the row "draft PRs over STALE_DRAFT_HOURS h with no live lane") once, then again at each batch.
- Until no `doing` status is typed, a `doing` or `active` step with no live lane is a **stalled step**. A live lane is a live step lease `step-<id>`, or an open PR on branch `<id>` or `lane/<id>`. The build also still holds a parked read of old session tags (skill `roadmap`). Rulings: owner 2026-11-07 12:22 CST; coordinator 2026-11-07 12:33 CST and 14:40 CST.
- An answered waiting-page item whose lane is gone is stalled too.
- Each stalled step needs a disposition:
  - **resume**: a lane goes live.
  - **pause**: the step's `paused` field gives `why`, `decides` (owner, coordinator or triage), `at` (ISO time with zone) and `by` (triage).
  - **done**: status `done`.
- An unknown live read shows unknown. It never shows empty.

## Mechanisms

- `skills/roadmap/build.py` prints a `stalled step:` line for each stalled step. It exits 1 after it writes the page.
- The Status tab lists the stalled steps and the waiting items whose lane is gone, under Work in progress. A mark by that heading counts the stalled steps.
- `lint/report_guard.py` holds triage's Stop while stalled entries stand. The first Stop with entries refuses unless an owner override is live. A Stop after a refusal (`stop_hook_active`) is released when Input Needed names every stalled id and item n, or when an owner override is live. A held Stop ends with the report's correction tail (`CORRECTION_TAIL`), which `emit_stop` adds. For a build that ran through `verdict`, the guard reads the log file that `verdict` printed. A verdict-run build whose log is missing or unreadable is skipped, and older entries stand.
- `build.py` reads `doing` from the open pull requests: the live file's pull rows, else, for the status file, GitHub's list. A failed read leaves the stored statuses and sets `doingWhy`. The hosted page reads its own live pulls, and `merge/merge_lost_work.py` reads the bodies it already holds.
- Owed, not built: the backlog pass, above. The status drift row must then stop reading any merged proof as done.

## Coordinator rulings

Process picks, reported to the owner, 2026-11-06 11:48 and 12:49 CST:

- Triage clears the backlog from an audit before the hold merges.
- The hold sits in triage's Stop.
- A live `doing` step reads "In progress".
- `lane/<id>` counts as the lane.
- Part 2, 2026-11-06 14:38 CST: the build lists ready-not-started steps (`todo` or `ready`, phase
  `now`, no live lane, no valid `paused` field, no open unanswered item). `ready` reads as todo. The
  `Unstarted:` refusal is held until a re-measure (debt `unstarted-guard-held`, the Unstarted guard
  is held).
- 2026-11-06 15:13 CST: `ready` reads as todo everywhere. A `ready` step that an open PR names gets
  the red pair line, as a todo step does.

## Cost

No long-lived process and no timer. Per Stop, the hold adds:

- No stalled entry: no transcript read. It reuses the records the Stop already read.
- Entries: one read of `lease/triage` on origin (`_own_role_proved`; at most 4 git starts, time unmeasured).
- A Stop after a refusal (`stop_hook_active`) with entries: that read, and the read of the reply for the Input Needed check (`last_reply`, since the hook carries no reply text).
- Each verdict-run build in the transcript: one log read (unmeasured).
- A build result in the transcript: `build.py` loads for its line prefix (unmeasured: no test counts the load).
- A lifted override: one claim-marker file, once per override (unmeasured).

`build` reads the live file triage already writes.

Kind: build
Plan: docs/decisions/stalled-steps.md#the-ruling (all)
Home: skills/roadmap/build.py
Home: lint/report_guard.py
