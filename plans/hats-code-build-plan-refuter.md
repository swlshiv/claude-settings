# Hats code build: refuter verdict

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hats-code-build-for-refuter.md

## Plan, word for word

**Verdict: revise.** The plan is mostly right. One premise fails more deeply than the plan says. One verdict-table row adds a check the order does not ask for. One sheet item is dropped as "unknown" when the code answers it.

**Extra parts in the input:** none of substance. The plan's closing process line (TaskStop, scratchpad copies) is the planner's note, and I ignored it.

**1. Premises** (checked at a19dd11466, which is origin/main)
- P1, P2, P7, P8 hold. Triage is proved only by the cloud tag or the local role file (`hooks/guard_merge.py:2958-2973`). Both callers in `lint/report_guard.py` pass no session id (`:1844`, `:4010`), so a local session can never prove the page writer. Decision `lease` (the lease tool) says "Not built: every guard that reads a lease".
- P3 holds. Rule b in `hooks/session_role.py:79-85` and the check at `merge/merge.py:9404` let a local session with no role file merge unjudged.
- P5 and P6 hold. The local ref shows readAt `2026-11-18T14:38`. I did not fetch it.
- P10 holds (`merge.py:8896-8901`).
- **P4 fails harder than the plan says, and Q1 rests on the wrong reading.**
  - The notice check runs at `merge.py:6875`, right after the merge lands. It passes only when readAt is later than the merge commit's time (`:9079`). The test builds that by setting readAt to the merge time plus 1 s (`merge/test_merge.py:1472`).
  - No rebuild can land between the merge and the check, so the notice prints on every merge by design. Q1 option (a), "rebuild after each merge", cannot stop it.
  - Q1 option (b) also has to get past two checks in `skills/roadmap/build.py`:
    - the 60-minute age limit (`STALE_LIVE_MINUTES`, `:185`, checked at `:887`);
    - "no sessions list" (`:893-894`). That list comes only from `list_sessions`, which is an MCP tool (`docs/decisions/session-tiers.md:270`).
  - If either check fails, `merge.py:9088` prints the owed line anyway, in its "reads unknown" form.
- P11 is unknown, but the code narrows it. A local session without `list_sessions` cannot clear the notice even when it holds the triage lease. So the end-state sentence "the holder can then rebuild the live file" is unproven for local sessions.
- P12 (the PR states by REST): I did not re-read them.
- **P13 fails.** The A-items can be found. `ledger/group-plans/claude-settings-role-definitions-plan.md:31`, lane 4, names the files and complaints: `self-role-claim`, the `roadmap-one-writer` steer, `lane-step-dup` and the pick guard.

**2. Simpler route**
- **The notice.** Stopping it is a small `merge.py` change in `idle_lanes_after_merge` (`:9035-9094`), and it does not depend on hats. It shares no lines with PR1, PR 4245 or PR 4250, so it can land beside PR1. It changes the behaviour that decision `session-tiers` cites through `IDLE_CITE`, so it needs the owner's Q1 answer. Q1 should be re-worded with the real options:
  - (b) count the file fresh when it was read after the previous merge, inside the 60-minute window and with a sessions list;
  - (c) accept the notice;
  - (d) print the owed line only when the owed-path lane list is not empty.

  Without this, no PR in the plan "alone stops the daily pain", which the brief asked for. The plan should say so plainly and list the notice fix as its own PR.
- **The local merge.** After PR3 deletes the role file and `CS_SESSION_ROLE`, every local session merges unjudged (rule b), with no merge lease. That already gives the brief's local end state. So PR2's local half is not needed: the lease-holder `--head` refusal, the own-repo limit and Q3. Cut PR2 to the cloud swap from tag to lease, which is on the sheet (N16 and N17). What this gives up: no local merge gate is added.

**3. Gaps**
- **A check beyond the order.** The table row "Local confirm by a batch-runner lease holder with no `--head`: allow → refuse" adds a check that only sessions taking a lease meet. A session that skips the lease merges with fewer checks, so the guard punishes the correct act. It is not flagged as an owner question; Q4 covers only sessions with no hat. Either drop the row or make the gate cover all local sessions (Q4 b), and ask the owner which.
- **`lane-step-dup` is dropped.** It is guard rule "one lane per step" (`guard_merge.py:3657-3780`). It reads `cs-step` tags through `list_sessions` (`hooks/own_session.py:312`), and local lanes have no tags, so it ties to the new gap in Q9. N16 names it, so a PR must scope it, or Q9 must carry it.
- **The order of PR 3709 and PR 3286 is off.** N9 says "first revive or close PR 3709 and PR 3286". The plan closes 3709 only in PR3. 3709 (self-role help reads) is outdone by PR1's message change. Closing it before PR1 can be undone (a reopen).
- **A missing red case.** PR1 has no red case for an agent of the holder pushing to the roadmap. The ruling says the holder's agents work under the lease (`session-tiers.md:23` and `:46`). The plan lists which id an agent records only as a risk. Make it a red case, or a stated unknown with a measurement step.

Files read: `C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\skills\roadmap\build.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\session_role.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\lint\report_guard.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\lease.md`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\session-tiers.md`, `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\claude-settings-role-definitions-plan.md`. I started no background tasks.
