# Coordinator role: plan (approved 19:36 CST Dec 7, ruling own-1066-a-approve-coordinator-plan)

Refuter: refuter opus, 2026-12-10, HOLDS WITH CHANGES (read after the build; its changes are filed as notes `lane-board-one-bad-row`, `lane-nudge-proxy-is-updated-at` and `lane-board-done-flag-vs-idle-lanes`, and as step `make-live-copies-updated-at`)

Lane: coordinator-role. Owner picks so far (Dec 6, 17:19 to 17:40 CST, typed in this lane's chat): all checks in one plan; lane board built fresh from R54 after an agent scans the old branches; role text delivered by all three paths (a, b, c).

## One home per duty

| Duty | Home (the one place it is written) | Others point to it |
|---|---|---|
| Role text a typed coordinator reads | `operating-model.md` Coordinator bullet (the lint-checked role text) | `brief-coordinator.md` shrinks to fill-ins, done-check, report cap |
| Merge and build limits | decision `standing-merge-grant` plus rule `roles-orchestrator-never-builds` | brief, `session_start.sh:48`, `session-tiers.md:189` drop "never merges" |
| Lane state | lane board row, record branch (R54) | handoff holds only the board's last read |
| Nudge | R56, as ruled | operating-model:16, 58-59 |
| Archive | one `session-tiers` section: batch runner archives PR lanes after merge; coordinator archives the rest | brief, operating-model |
| Spawn, incl. ad hoc | `bin/lane-start` plus one intake paragraph | brief |
| Report (no noise, claims read first) | `shiv-stylisms` plus checks below | brief |

## Work, in order

1. **Fix the lies.** Remove "never merges" (brief:15, `session_start.sh:48`, `session-tiers.md:189`); restore the owner-ask build carve-out; fix `roadmap/SKILL.md:50` (triage writes `lane`); `brief.md:49` (lane questions go to parent); `README.md.tmpl:9`; lane effort note (medium to high). Check: `git grep` for each old sentence finds none.
2. **Role text delivery.** (a) `lease take <hat>` prints role-text path and brief path; the take at session start landed with PR 4423 (hats 3b-1). (b) role-word match in the session-start check. (c) widen the project-ops skill description. Remold `lint/test_check_project_ops_roles.py` so each role's text must be reachable from its take. Red first.
3. **Lane board, fresh from R54.** One new upkeep row in the roadmap build, named `lane board` (not "session board": main uses that name for a Health row and a mod). Fields: session, step, PR, flag (silent, waiting for action, done, failed). Source: `list_sessions` page read the build already does; no new process, file or timer (a spy test proves it). Keep from the old branch: the boundary tests, lowest-PR rule, one-unknown-entry rule, 13-mutant review. Drop: the `cs-build:*` tag filter (tags are being retired; use the roster and lane branches). Standing sessions are not flagged silent. Triage writes the list to the record branch and sends flagged lines to the coordinator (R54 points 2 and 3). Open: whether `updated_at` exists on WORKING rows (unmeasured; a wrong name reads "unknown", loud and safe).
4. **Nudge, as R56 ruled.** At each R54 read (triage publish, batch merge), flag a lane whose step another step's `blockedBy` names, or an express-list step, that has sent no report or message since the last read. Triage flags; the coordinator sends one line; no broadcast. Lanes nobody waits on show in the board row and in the coordinator's next report as an act (archive, nudge, or reason to wait). Refuter (opus, Dec 6 17:43 CST) revised the lean to this: no push-time read (`git ls-remote` gives no time), no new threshold.
5. **Archive.** Resolve `session-tiers.md:96` against `:103`, `:99` against `:103`, and the "alone" clash at `:101`. Add a path for a lane the owner started with no PR (`:105` known gap).
6. **Spawn.** Ad hoc owner-asked lane: the coordinator files a step first (owner, 17:48 CST Dec 6, typed in the question box), then runs `lane-start`; the intake paragraph says so. Refused `start_session` on a turn the owner did not type: one procedure (propose the card with source_branch and branch_name set; do not fall back silently). Add the missing "set your own branch first" line to `brief.md` (promised by `lanes-start-as-agents.md:13`).
7. **Report checks.** Build, not duplicate, the open steps: `coordinator-relay-only-landings`, `report-claim-from-unchecked-premise`, `relayed-question-reaches-page`, `question-reaches-writer`, `route-reads-lane-scopes`. Each cited by step slug; this plan adds no second copy.
8. **Close stale PRs.** #3959 and #3709 (both superseded by the lease); #3459 (its idea returns as item 4).

## Not in this plan

- Hats and leases code (step `hats-code-build`, PRs 4404, 4423): coordinated through the Mac-Windows diplomat lane, not touched.
- Tag-guard retirement beyond the board: no ruling retires all tag guards; about ten still read tags. Needs its own question.

## Proof per item

Each check goes red on the old behaviour, then green (`test-practices` P2, P12). Items 1 and 2 touch a rule's wording and a hook, so they get a fresh reviewer; item 3 gets one too. Docs-only edits merge on green.

## Open questions

1. Does `done` on the board stay beside `merge --idle-lanes` (which lists the same lanes) or replace its coordinator copy?
