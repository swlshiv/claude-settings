# Full-Mac brake for started sessions: plan and refuter (run wf_1317e0be-c69, Dec 24, main a9254a6db1)

## Plan

Replace the tag-based stop with one that reads the app's own session file. Build on #5761 after it merges, or stack on its head. Do not revive `lane_session_hit`.

**1. Measure on the Mac (read only, blocks act 2).** In `local_*.json`, print key names and counts only. Find the key naming the starter. Compare four sessions: owner-started, started by another, owner-forked, triage. If owner forks carry the key, find what tells them apart. If no key exists, stop and report.

**2. Failing tests first.** Test-author, `tests/guard/s39497-load-brake.py`: remold the lane cases (practice P12) with a host id and a fake session file.
- Red on the base: started session, memory over Full, Bash and Write are refused by `load-brake`.
- Green controls (P2): no starter; live hat lease; under Full; cloud; not a Mac; missing, duplicate or unreadable file.
- Recovery: git add and commit pass; the sweep passes; the sweep chained to another command is refused.
- Cost: under Full, no session file opens and no git starts.

Assert the refusal's rule, not a crash (P3).

**3. Reader.** `hooks/override.py`: split `desktop_record(local_id)` out of `desktop_chats`; both use it. Add `desktop_starter(local_id)`, with the measured key as one constant. Run the existing relay tests in `hooks/test_local_time.py`.

**4. Brake.** `hooks/guard_load_brake.py`: add `started_session_hit(payload, tool)`, called in `hooks/guard.py` after `running_agent_hit`. Order, cheapest first:
1. Mac, not cloud, no `agent_id`, tool in `RUNNING_AGENT_TOOLS`, host id present.
2. Load at Full.
3. Not `last_commit_call` or `audit_cleanup_form`.
4. The session file names a starter.
5. No live hat lease is this session's, matched on the `local:` or `holder:` line. Put this reader in `hooks/own_session.py`, over `_live_leases`.

An unknown read allows the call. The refusal names the reading, says commit then stop, and says to report to the starter with `send_message`.

**5. Mutants.** New file in `hooks/mutants/`: drop the lease exemption, the starter test, and each recovery form. Each must be killed.

**6. Records, same PR.** Rewrite in place: `docs/decisions/machine-load-brake.md` (lane sessions, not covered, last commit, main session, which calls read, cost), `.claude/rules/hooks.md`, `docs/plans/step-lease-readers.md`, the Full row note in `hooks/limits.json`. Cite the ruling.

**Done check.** Load-brake family, relay tests and mutants pass through `verdict`. Then one live Mac check: with a test reading forced to Full, a started session is refused, the coordinator is not, and a commit passes.

**Risks**
- Each shell or file write of a local Mac session gains one load read. The file and git reads happen only at Full. Record the measured cost.
- A file format change by the app silently turns the stop off. State this in the record.
- A standing session that has not taken its lease is stopped. The owner's `override load-brake` lifts it.
- The lease is read in the call's checkout, so a coordinator working in another repo's folder may read as hatless. Test it; if so, read the session's start checkout.
- A command already running continues.

Premises:
- All code cites are origin/main at a9254a6db1 unless another ref is named.
- HOLDS (ruling): on a full Mac, a session recorded as started by another cannot run commands or write files, standing roles excepted. roadmap/rulings/own-brake-stops-started-sessions.json:5; card text waiting/items/brake-started-sessions.json. It replaces the older plan line 'Local lanes get no new brake' (docs/plans/step-lease-readers.md:37).
- HOLDS: today's stop needs CLAUDE_CODE_REMOTE_SESSION_ID and the tag cs-build:lane. hooks/guard_load_brake.py:763-786 (lane_session_hit), called at hooks/guard.py:2453. No start writes that tag any more (body of PR 5730).
- HOLDS: agents are already stopped at Full by running_agent_hit, hooks/guard_load_brake.py:739-755. Full is judged by load_full and cpu_full in the same file (789-815).
- FAILS (brief): #5770 is not prior work for this. It changes mail time bounds only (hooks/mail.py, bin/mail, page_grant.py, tests and records) and touches no brake file (REST file list, head 085c7b8c84).
- HOLDS (missed prior work): #5730 is open and not a draft, head 1b33d0d783. It deletes lane_session_hit and records that no other proof takes its place. #5761, open and not a draft, head d814f5175d, contains #5730; its body says #5730, #5739 and #5761 land in one merge. I found no open PR title or brake-named branch that builds the new stop.
- HOLDS: a local session knows its own desktop id with one env read. hooks/own_session.py:29-36 (local_session_id, from CLAUDE_CODE_HOST_SESSION_ID). Measured on the Mac desktop app only (docs/decisions/lease.md:46).
- HOLDS: a reader of the app's session file already exists. hooks/override.py:1203-1227 (desktop_chats) finds Claude*/claude-code-sessions/*/*/local_<uuid>.json. It reads only the chat ids.
- UNKNOWN: the key in that file that names the starting session. get_session shows parentSessionId (docs/debts/session-tags-not-readable.md:16). The raising session reported that the app's files name a starter for 910 of 1,409 sessions (waiting/items/load-brake-spawned-sessions.json). No repo code reads the key, and this Linux session cannot see the Mac's files.
- UNKNOWN: whether that key is also set on a session the owner forked himself.
- HOLDS: a parent id alone does not make a lane, since triage carries one. docs/decisions/machine-load-brake.md:20. So the exemption must be a separate proof.
- HOLDS: standing roles are proved by a live hat lease, read from local refs with one git process and no network. hooks/own_session.py:333-354 (_live_leases). The hats are coordinator, triage and consultant (hooks/lease.py:81-82).
- HOLDS: the Resource Manager and child-repo runners have no hat lease. docs/decisions/lease.md:15. The coordinator started the Resource Manager (roadmap CLAUDE.md, Standing sessions).
- HOLDS: strict recovery forms exist. last_commit_call, hooks/guard_load_brake.py:712 (git add and commit only); audit_cleanup_form, :917 (the janitor sweep, or rm -rf under /tmp). recovery_act in hooks/guard_stream.py:1997 is too wide: one git segment spares a whole script.
- HOLDS: the owner's commit-first words were recorded for agents, not lane sessions. docs/decisions/machine-load-brake.md:19. Extending them rests on this brief's 'a recovery act must stay possible'.
- HOLDS: `override load-brake` lifts a brake refusal. docs/decisions/machine-load-brake.md:31.

Open question the planner raised: Does "standing roles excepted" cover standing sessions that hold no hat lease, such as the Resource Manager, which the coordinator started? (a) Recommended: only a live hat lease (coordinator, triage, consultant) exempts a session, so a full Mac stops the Resource Manager's commands, and the coordinator or your `override load-brake` recovers. (b) The Resource Manager is exempt too: it can still free simulators on a full Mac, but it first needs a hat lease of its own, which is a small extra build. The build can start on (a) and add (b) later.

## Refuter verdict: fix

- VERDICT: revise. The plan's direction holds: main has no working stop for a started local session, and #5761 removes the dead one. Four things change the acts: the exemption can misread the live coordinator, the plan misses a key name already on record, it narrows the ruling, and it does not name the session that owes the build. I read origin/main at 1faf51bba4, origin/roadmap at 54229469ca, #5761 at d814f5175d and #5730 at 1b33d0d783. I made no GitHub API call, so the PR states (open, draft, landing order) are unchecked.
- PREMISE FAILS (standing roles are proved by a live hat lease matched on `local:` or `holder:`). The live record on refs/remotes/origin/lease/coordinator holds only `holder: 04482c49-fcd8-4742-8dd0-a819ed263782`, `repo:` and `taken: 2026-12-07T19:51:47Z`. It has no `local:` line. Its holder is a bare CLI chat id, because `holder_id` returns CLAUDE_CODE_SESSION_ID for a local session (hooks/lease.py:117). hooks/override.py desktop_chats says a compaction or resume starts a new chat file and keeps the old ids in priorCliSessionIds. If the coordinator's chat id has changed since Dec 7, neither line matches and the coordinator reads as hatless. Whether it has changed is unknown from here. FIX: also match the bare holder against the session's own cliSessionId and priorCliSessionIds, from the same session file the plan already opens. Add a test with an old-chat holder and no `local:` line. Today's harm is limited: docs/decisions/start-lane-mod.md says the coordinator shows no parent session.
- PREMISE INCOMPLETE (the starter key is unknown). The debt line the plan cites, docs/debts/session-tags-not-readable.md:16, also says: '`name` and `startedBy` appear only on a session another session started.' That is the ruling's wording almost exactly, and the plan does not mention it. It describes list_sessions rows, so whether the on-disk file holds it is unknown. FIX: act 1 must look for `startedBy` as well as `parentSessionId`, and prefer the one that is absent on a session the owner forked. The fork risk is real: the app's own refusal text joins the two cases, 'started by another session or forked from one' (docs/decisions/start-lane-mod.md, Cause).
- GAP (the lease is read in the wrong checkout). The plan lists this as a risk to test later, but the code already shows the failure. `_live_leases` (hooks/own_session.py) runs `git for-each-ref` in the folder it is given and returns None only when git fails. A checkout of another repo, or one that never fetched the lease refs, returns an empty list. That reads as 'no hat', not 'unknown', so the plan's rule that an unknown read allows the call does not save a started triage session working in another repo. FIX: settle the checkout in the plan, and add a red test for a hat holder whose cwd is another repo.
- RULING NARROWED (open question, option a). The ruling and card 1361 say 'standing roles excepted', with no hat-lease condition. The roadmap branch's CLAUDE.md lists the Resource Manager under 'Standing sessions', started by the coordinator. docs/decisions/lease.md:15 says it has no hat lease. So starting the build on (a) stops a session that the ruling can be read to except. The other side: GLOSSARY.md:66 and docs/decisions/resource-manager.md call that role planned, not built. The question is fair, but (a) is not a neutral default. Put it to the consultant or the owner before merge, and name (a) as a departure if it ships.
- GAP (who builds, and where). Card 1312 (load-brake-spawned-sessions) names owner local_a38a704d-998a-4186-a8eb-cd4dcb0f6f7d, and card 1361 says the session that raised it builds it on a yes. The step note says no lane holds it yet. The plan names neither, so two sessions could build it. Act 1 and the final live check also need a session on the Mac, which this cloud session is not. FIX: give the build to that session or a named Mac lane, and take the step lease first.
- HELPER WITH A HOME. Plan step 4.5 adds a new hat reader to hooks/own_session.py. That file already has `lease_held_by(where, hat, holders)`, which compares the holder line and returns None on an unread, and `lease_rows_read(where)`, which returns each live hat's send id, taken from the `local:` line. hooks/swlshiv_precompaction.py `_holds_coordinator_lease` already builds the own-id set for the first. All of them survive in #5761's own_session.py. Extend `lease_held_by` to accept the `local:` line rather than add a sibling.
- PREMISE HOLDS: the ruling's text and quote are as cited (origin/roadmap roadmap/rulings/own-brake-stops-started-sessions.json:5). It covers every started session, with no lane label.
- PREMISE HOLDS: `lane_session_hit` needs CLAUDE_CODE_REMOTE_SESSION_ID and the `cs-build:lane` tag (hooks/guard_load_brake.py:763-786, called at hooks/guard.py:2453). Agents are stopped by `running_agent_hit` (739-755). Main at 1faf51bba4 is newer than the plan's a9254a6db1; the newest commit I see on the brake file is 7e5aa1d977.
- PREMISE HOLDS: #5761's machine-load-brake record deletes the tag stop and says 'No other proof of a lane takes its place, so local lanes get no new brake'. The new ruling overturns that sentence, so building after #5761 and rewriting that record is right. If #5761 stalls, the ruled stop waits with it; the plan names stacking on its head as the other way.
- PREMISE HOLDS: `desktop_chats` (hooks/override.py) finds the session file by glob and reads only the chat ids. `local_session_id` reads the desktop id from one env value. docs/decisions/lease.md:46 limits that to the Mac desktop app.
- PREMISE HOLDS: a parent id alone is no role proof, since triage carries one (docs/decisions/machine-load-brake.md:20). The commit-first ruling covers agents, not lane sessions (same file, line 19). Extending it here rests on the brief's 'a recovery act must stay possible', and the plan says so.
- PREMISE HOLDS, WITH A LIMIT: `last_commit_call` and `audit_cleanup_form` are strict forms. They save work and free disk only. At memory or CPU Full a stopped session still cannot run `kill` on a process it started. Recovery then goes through an unbraked session or `override load-brake`. The record should say this, as the current one does for agents.
- UNKNOWN: whether the on-disk session file holds any starter key, and whether the hook inherits CLAUDE_CODE_HOST_SESSION_ID in every started Mac session. The 910 of 1,409 count is the raising session's report and is not checked here. The plan is right to block act 2 on the measurement.

Simpler route: There is no route that drops the new check: the ruling needs a stop that main does not have. A smaller build reaches the same outcome. (1) Measure `startedBy` and `parentSessionId` in the Mac's session files. (2) Add one reader in hooks/override.py that returns the starter and the session's chat ids from a single file open. (3) Extend the existing `own_session.lease_held_by` to match the `local:` line, and pass it the chat ids, the host id and `lease.holder_id`. This replaces the plan's new hat reader and also covers a coordinator lease that has no `local:` line. (4) Add `started_session_hit` beside `running_agent_hit`, sharing its load and last-commit steps. (5) Put the mutant rows in the existing hooks/mutants/load-brake-modes.py, or keep a new file if one file per rule is wanted. It gives up nothing the ruling asks for.

A fallback if the session file has no usable key: read `parentSessionId` from the session's own get_session record in its transcript. `own_session_ccr` already returns a desktop record whole, and hooks/guard_merge.py `_desktop_archive_hit` already treats that key as the sign of a lane. It needs no private app file. It gives up coverage: it sees only a session that has read its own record, and hooks/session_start.sh prompts that read only for cloud sessions or sessions with a remote id. So it is weaker than the plan's file read and should not be the first choice.
