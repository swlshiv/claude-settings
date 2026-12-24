**PARTIAL. Slice 5 as briefed cannot work for `merge --idle-lanes`.** When a lane gives its step lease back, the released record keeps no holder. So the lease cannot find an idle lane, which is the only kind of lane that list shows. I planned slice 5a: step leases mark a step live in the roadmap build. I propose 5b: `idle_lanes` finds a finished lane by the step record's `lane` field. 5b waits on owner question Q1. I read origin/main at 035c00634d92. I changed no file.

## Premises (source kind, verdict)
1. A step lease names the session that holds it (code: `hooks/lease.py` `_taken_message`). **Holds** while the lease is live.
2. Slice 5 can find a lane's session by its step lease (brief). **Fails** for idle lanes:
   - A give back writes only `lease`, `expires: 0`, `released:` and `by:` (`hooks/lease.py` `_released_message`, line 383). It writes no `holder:` and no `local:`.
   - `_push_record` (line 329) runs `commit-tree` with no parent, so the ref keeps no earlier holder.
   - A lane gives its lease back when its step is done (`skills/project-ops/templates/operating-model.md:125`; decision `lease`, line 17).
   - `idle_lanes` lists only lanes whose status bucket is completed or review ready (`skills/roadmap/build.py` `idle_lanes`). Those lanes have already given the lease back.
3. A lease's send id matches a live-file session id (code: `own_session.record_send_id`). **Fails for local lanes, unknown for cloud lanes.**
   - Measured: the one live step lease, `step-session-tags-retired-readers-rest`, has a bare-uuid holder and `local: local_4d0f…`.
   - All 2304 session ids in the live file are `session_…`, so a local lane's lease never joins a row.
   - Whether a cloud lane's `session_X` holder matches is unmeasured (decision `lease`, line 16).
4. The live file carries no branch per session (the plan file, slice 5). **Holds.** Its rows have only id, session_status, status_bucket and tags.
5. Who writes the live file. The page writer does (`skills/roadmap/SKILL.md:79`; `record-branch/roadmap/README.md.tmpl:18`). **Holds on paper, not in practice.** The file on origin/roadmap was last written on 2026-11-18, 33 days ago. So `live_work` reads every live row as unknown today, and the after-merge pass builds no report. No live behaviour can show a change, so the tests carry the whole proof.
6. Slices 1 to 3a are on main (brief). **Holds:** `bcc25722cde`, "Guards read a step lease beside the tags", is on main.
7. Slice 5 runs after branches `cloud-any-pr-merge` and `cloud-any-pr-merge-2` (the plan file, slice 4 line). **Fails:** neither branch is on main. They are 5 and 7 commits ahead. Both touch `merge/merge.py`, but not the idle-lanes code (lines 7503 to 7720).
8. Draft #5212 (slice 4a) and draft #5211 (slice 4b) do not touch `build.py` or `merge/merge.py` (brief). **Holds.** That is the brief's claim; I did not read their diffs.
9. Closed PR #4789 (the roadmap tag readers) has findings F1 and F4 to carry (brief). **Unknown.** Their text is in neither its branch files nor its commit subjects, and the brief allows no gh call.

**Simpler route the facts open:** `bound_lanes` in `build.py` already binds a lane by the step record's `lane` field, "never a session tag". 1627 of 3288 step files on origin/roadmap have a `lane` field, and 680 of those hold `session_` ids. That field can find a finished lane. A lease cannot.

## Acts, in order
**Act 1 (5a). Step leases mark a step live.** File: `skills/roadmap/build.py`.
- Add a reader `read_step_leases(repo)`. It returns ({slug: send id}, None), or (None, why).
  - It calls `lease.tips(repo, "origin", step_lease_name(""))`.
  - It imports `lease` inside the function, because `lease` also loads `own_session` and `override`.
  - It checks the checkout's origin against the slug with `git_reads.github_repo`.
- `live_work` gains a parameter for the leases. Each live lease's slug joins `liveSteps` and `sessionSteps`.
- Each lease also adds a `liveRows` entry. Its key is the send id, or `lease:<slug>` when the send id is empty. A lane's own lease then holds its own drafts, which is the safe side.
- A failed read sets a reason (`leaseWhy`). With it, the stale-draft row reads unknown, laneless and `next_act` read unknown, and `joint_pulls` gives no line.
- The tag read stays beside the leases until slice 7.
- Callers that pass the leases: the build's main path and `idle_lanes_report`.

**Act 2. `idle_lanes` holds a lane whose lease is still live.**
- A tagged idle row whose id equals a live lease's send id prints `hold (step lease step-<slug> still held; lane <id>)`.
- This only adds refusals.

**Act 3 (5b, waits on Q1). `idle_lanes` finds lanes by the step `lane` field.**
- `ours` becomes the tagged rows plus each row that some step's stripped `lane` field names. This reuses `bound_lanes`' key.
- `mine` gains the steps whose `lane` field is that session.
- Departs from: the plan's pick "an untagged lane is still listed as before". Today an untagged lane gets no line; after this act it can be listed.

**Act 4. `merge/merge.py`: text only.**
- `idle_lanes_read` (line 7508): add the lease hold to its list of holds.
- `idle_lanes_after_merge` (line 7565): add the lease read to its cost.
- No logic changes, because the merge tool takes its entries from `build.idle_lanes_report`.

**Act 5. Docs.**
- `build.py` module docstring (lines 46 to 51 and 92 to 98), the `live_work` docstring, and the `idle_lanes` cost line. That line says "runs no process", which is no longer true.
- `skills/roadmap/SKILL.md`, lines 103 to 106.
- `docs/decisions/session-tiers.md`, line 103 (the cost of `merge --idle-lanes`).
- `docs/decisions/lease.md`, lines 16 and 37 (the "Not built" lists).
- The slice 5 line of `docs/plans/step-lease-readers.md`.
- **Overlap:** session-tiers.md, lease.md and the plan file are also in #5212 and #5211. Do Act 5 last, after both drafts merge.

## Tests
Files: `skills/roadmap/test_build.py` and `merge/test_idle_lanes.py`.
- Each case goes red first through `bin/red-run` (P2), and its assert fails for the named cause, never a crash (P3).
- To get a real red, stub `build.read_step_leases` with monkeypatch `raising=False`. Old code then ignores the stub and gives the wrong verdict instead of crashing.

Cases:
1. A draft on `lane/s1` with no tagged session and a live `step-s1` lease is left out of the stale-draft row. On main it is listed.
2. A doing step whose only lane is a lease is not flagged as having no live lane.
3. A failed lease read makes the stale-draft row read unknown, and gives no joint line.
4. A tagged idle lane whose live lease names it prints the hold line. `merge --idle-lanes` counts it as held.
5. Controls (P11): a released record, and an act lease whose pids are dead, give no liveness.
6. Fixtures (P8): the measured local shape (bare uuid and `local:` line) and a cloud `session_` holder.

**Mutant rows: none possible.** `hooks/mutate_guard.py` `TARGETS` (line 94) has no target for `build.py` or `merge.py`. So each case's recorded red stands in for a mutant (P10), and no case is deleted (P9).

Merge practices used: M3 (merge only a head that merges cleanly with main and whose own run is green), M6 (a fix check on each fix diff), and M7 (any new note in its own file).

## Cost of the new read
- `lease.tips`: 1 `ls-remote`, plus 1 fetch and 1 `log` when a record is new to the process, all inside the 10-second `READ_BUDGET_S`. An older git without `--porcelain` starts 5 processes.
- It runs once per build run (the page writer's publish), once per `merge --idle-lanes`, and once per after-merge pass that builds a report. Today that pass builds none, because the live file is stale.

## Where the new read refuses less than the tag read
- An ended lane: the lease names no holder after a give back (premise 2). The tag read must stay for idle lanes until Act 3 lands. **Slice 7 cannot remove the tags from `idle_lanes` before then.**
- A lane started without `bin/lane-start` takes no lease, so only its tags find it.
- A local lease never joins a live-file row, and the cloud join is unmeasured. A send-id join therefore never clears a lane: it only adds holds.
- An item's lane is live today by its `cs-topic` or `cs-build` tag (`lane_live`, `item=True`). The step lease has no such key. Leave it on the tags.

## Leave alone
- `SESSION_SOURCES`: do not register the lease reader there.
- `bound_lanes`, `lanes_to_check`, `keepSessions`, `status_drift`.
- #4789's F2 and F3 (they keep what main does).
- The hook guards (slices 3 and 4), and tag removal (slice 7).
- The stale live file. It is a separate finding, not this slice's fix.

## Owner questions (none blocks 5a)
- **Q1. How does `idle_lanes` find a finished lane once the tags go?**
  - (a) The step `lane` field. **Recommended:** it already exists and needs no tool change.
  - (b) A released lease record keeps its `holder:` and `local:` lines. This changes `hooks/lease.py`.
  - (c) The tags stay for idle lanes after slice 7.
  - Departs from: "an untagged lane is still listed as before" (the plan file, picks section).
- **Q2. Does the 2026-12-13 step-lease ruling count as the owner naming a network source?**
  - Owner page item 894 says the stale-draft row's lane check stays on the live file until he names a source (`build.py`, the `SESSION_SOURCES` comment, line 1658).
  - Act 1's lease read feeds that same lane check.
  - Recommendation: yes. The ruling makes the step lease the lane's key.

## Unknown
- The text of #4789's F1 and F4. The builder must read that PR's review.
