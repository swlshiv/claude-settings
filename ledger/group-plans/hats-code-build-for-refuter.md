# Task brief and plan for the refuter (word for word)

## Task brief

# Brief: land the hats code (N9, N14, N16, N17)

## The order

Owner, 19:24 CST Dec 3, 2026, by Mac mail 6fc5224afc13, on "moving the hats code up":
"tell it to land this with its own subagents if all of its lanes are busy right now".
The Mac lane's gloss of the scope: land N9 (how a session takes a hat), N14 (the lease that
proves it), and N16/N17 (local sessions merging under a hat) now.

His complaint, same mail: "so basically the prose was updated to ban rigid lanes but the code
still forces tags only cloud can make".

## The pain, as read on main today

- PR 3884 (219a92c363) landed records only. Decision `session-tiers` says a session wears hats
  picked from the request; the code still proves a hat two ways only: a role file written at an
  owner terminal launch (`bin/claude-role`, `CS_SESSION_ROLE`, hooks/session_role.py:24,75,79),
  or a cloud tag `cs-build:batch-runner` (hooks/guard_merge.py:2136 `role_proof_hit`).
- merge/merge.py:8798-8800 lists the roles; :9402-9404 is the confirm check. Rule
  `self-role-claim` (guard_merge.py:2176) refuses a mid-session claim.
- `merge --idle-lanes` needs no role (merge.py:9375, 8984). The notice "idle-lanes pass is owed"
  (merge.py:9035-9094) prints on every merge, because `roadmap/live/live.json` on origin/roadmap
  has `readAt` Nov 18 and only triage may push there (rule `roadmap-one-writer`,
  guard_merge.py:2894; triage proof :2958). No local session can take the triage hat mid-session.
- docs/decisions/session-tiers.md:23 says "Not built: the per-repo lock" and "Not built: a
  one-lane session's own merge as batch runner".
- Debt `local-triage-tier-proof` is open.

Line numbers are from reads earlier today; re-read each before you rest on it.

## The sheet items (open sheet, word for word)

- N9: how a session takes a hat, triage included (A3.4); first revive or close PR 3709 and
  PR 3286. Gate: after N1, K3, K4.
- N14: lease proves roadmap and page writes everywhere; self-role claim and roadmap-writer
  message fixed (A4.1, A4.2, A7.4). The merge-role lease replaces PR 3959 (held for good).
- N16: record-writer tier and standing holders follow the new roles; merge-role proof;
  lane-step-dup (A4.3, A4.7). Gate: after N14.
- N17: tier file goes entirely; its debt closed; lane handoff proof (A4.4, A4.5, A4.6, A4.8);
  merge.py free; the cloud tag merge proof goes with it. Gate: after N3 part, N8, N14, N16.
- step:local-hats-work-only-partly: a hatted local coordinator cannot merge (N16, N17); roster
  blind to local ids (N3 part); lease built but unread (N14, N8); how a session takes a hat open
  (N9). New gap with no id: local lanes skip the lane checks because `start_session` has no tags.
- Related, not ordered: N1 (writer stated once), N8 (lease lift by typed override).

## What the plan must give

1. Re-read on main: decision `session-tiers` (the hats, Delegation duties, each "Not built"
   line), `agent-model-cap`, debt `local-triage-tier-proof`, hooks/session_role.py,
   hooks/guard_merge.py (`role_proof_hit`, `self-role-claim`, `roadmap-one-writer`), the lease
   code that N14 calls "built but unread" (find it), merge/merge.py's role and confirm checks,
   and PR 3709, PR 3286, PR 3959 (state and diff size, by REST).
2. State the end the owner gets: a local session that the owner or a coordinator starts can take
   and prove a hat (coordinator, triage, batch runner) with no terminal relaunch and no cloud
   tag, so that it can merge under that hat and refresh the live file; the "pass is owed" notice
   stops printing once a pass runs.
3. Cut the work into the fewest PRs that each merge green alone, in landing order, each with:
   files, the test cases to write red first, the records to rewrite in place, and what it deletes.
   Say which of the sheet gates (N1, K3, K4, N3 part, N8) are real code dependencies and which
   are only ordering habits.
4. Name every guard verdict the change moves, as: act, main's verdict, new verdict. A hat is a
   safety boundary (who may merge, who may write the roadmap), so say what stops a session from
   taking a hat by mistake or from a misread task (rule `guard-guards-mistakes-only`: guards stop
   Claude's mistakes, not an attacker).
5. Add NOTHING beyond the order and the sheet items without flagging it as a question for the
   owner. List those questions, each with options.
6. Each PR runs through review rounds (decision `hold-unsafe-after-round-3`), the ready pass and
   the merge tool. Agents: test author first (red on main), then builder, then reviewer; Sonnet at
   most. No agent runs the whole quick-lint or a whole heavy suite.

## Limits

- The repo is public: no secrets or personal data.
- No new lanes; this session's own subagents build it.
- The Mac lane lands branch `start-card-matcher` (the session-start guard matcher line in
  settings.json); touch no line of that matcher.
- Another open PR, 4245, changes how the guard reads the git common dir; PR 4250 adds
  `cheap-lints --diff`. Avoid their lines or say where the plan meets them.

## Report

A plan of 120 lines or fewer: the end state, the PR list in order, the verdict table, the owner
questions, and the simplest first PR that alone stops the daily pain (the notice on every merge
and no local hat), named as such.

## Plan

# Hats code build: plan

## Brief, word for word

Read the brief at C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hats-code-build-brief.md and write the plan it asks for. The repo is C:\Users\ShivamSemwal\Clones\claude-settings (read `origin/main` with `MSYS_NO_PATHCONV=1 git show origin/main:<path>`; the checkout's main may be behind). Read only; do not run the whole quick-lint or any whole test suite. Return the plan as your report, 120 lines or fewer.

## Plan, word for word

The plan is below. One promise in the brief fails against the code: running an idle-lanes pass will not stop the "pass is owed" notice. It prints again on the next merge. The hats work is three PRs in a fixed order, and the first one alone gives a local session a triage hat.

**Premises** (in `premise-format`, marked holds / fails / unknown; code read at origin/main a19dd11466)
- P1 [read] The guard proves triage two ways only: a cloud tag, or the role file written at launch. Source: hooks/guard_merge.py:2958-2972, :3121. **Holds.**
- P2 [read] A local session cannot take a hat mid-session. Only `bin/claude-role` at launch writes the role file. Source: hooks/session_role.py:24, `write`. **Holds.**
- P3 [read] A local coordinator started through `claude-role` cannot merge, because `LOCAL_MERGE_ROLES` names only the batch runner. Source: merge/merge.py:8800, :8869, :9404. **Holds.** A plain local session with no role file merges with no check at all (rule b, :8869 `not judged`). That opens a simpler route for the local merge; see Q4.
- P4 [read] Running a pass stops the notice. Source: brief. **Fails.** merge.py:9079 calls the live file stale when `read_at &lt;= landed`, so the next merge prints the notice again. It stops only if the live file is rebuilt after every merge. See Q1.
- P5 [read] `merge --idle-lanes` needs no role. Source: merge.py:9375. **Holds.**
- P6 [read] The live file on origin/roadmap has `readAt` 2026-11-18 14:38. Source: local origin/roadmap ref, last commit Nov 26. **Holds**, but the ref was not fetched in this run.
- P7 [read] The lease tool is built, and nothing reads it as proof. Source: hooks/lease.py:83 `holder_id`, :208 `holds`, :291 `take`, :357 `lift`; docs/decisions/lease.md:24. **Holds.**
- P8 [read] A local session never proves the page writer or the triage hold, whatever proof exists. Both callers pass no session id. Source: lint/report_guard.py:1844, :4010. **Holds.** This is a defect.
- P9 [ruling] The lease proves the local merge too, and the role file goes entirely. "Merges are the consultant's to order." Source: owner 2026-11-24 22:35 CST, decision `lease`. **Unknown** whether the Dec 3 19:24 order is that consultant order. I read it as yes, through the Mac lane's gloss.
- P10 [read] On a standing merge, `standing_refusal` checks the session's own link `claude.ai/code/session_&lt;id&gt;` in the PR body. A local session has no such link. Source: merge.py:8913; the gates are cloud-only at :9408, :9550, :9557. **Holds.** PR 3959 skipped the link check locally and used the repo as the limit.
- P11 [read] A local session can build the live file. **Unknown.** Its `sessions` list comes from `list_sessions`, an MCP tool (skills/roadmap/SKILL.md:77-86; build.py:1548 has only the live-file source).
- P12 [measured] By REST at 19:4x CST:
  - PR 3709 (self-role help reads): open draft, dirty, +123/-16 in 7 files.
  - PR 3286 (model layout table): open draft, dirty, +907/-274 in 26 files, 1 line in `session-tiers`.
  - PR 3959 (local coordinator merge, HELD): open draft, dirty, +221/-47 in 12 files.
- P13 [notes] The A-item ids (A3.4, A4.1-A4.8, A7.4) are **unknown**. They are in no file I could read, so each PR's scope below comes from the sheet text.
- P14 [read] The hook id equals the Bash `CLAUDE_CODE_SESSION_ID` on Windows. **Unknown**: debt `local-triage-tier-proof` and lease.md known gap (b).

**End state, corrected.** A local or cloud session takes a hat with `~/.claude/bin/lease take &lt;hat&gt;`. It needs no relaunch and no tag. Holding `lease/triage` proves the roadmap push, the page writer and the triage hold. A hat lease proves the merge role. The holder can then rebuild the live file and run `merge --idle-lanes`. The notice still prints on each merge until Q1 is answered. The role file, the launcher and `self-role-claim` are deleted.

**Gates: real dependency or ordering habit**
- N1, K3, K4 are records only and share no code file. They are ordering habits.
- N8 is not a code dependency: `lease lift` (lease.py:357) and a branch delete on GitHub both work today. Q5 asks for one guard on `lease lift`.
- N3 part is real only for N17, and only if roster removal must end a lease. GitHub delete covers that today.
- N14 then N16 then N17 is a real order: each PR removes a proof the one before it replaced.

**PR 1: the triage lease proves the roadmap push and the page writer (N14 core, N9). It is the simplest first PR that ends "no local hat".**
- Files:
  - hooks/guard_merge.py `_own_role_proved` (:2958): for triage, it also passes when `lease.holds(root, "origin", "triage", &lt;id&gt;)` is true. The id is the hook payload's id, as `local_session_id` (:2437) uses it, compared with the stored holder.
  - `RECORD_REASON` (:2904): replace the cloud-only steer with `lease take triage`, else `lease show triage` names the holder to send to (A7.4, as I read it).
  - lint/report_guard.py:1844 and :4010: pass the session id and cwd.
  - The tag and role-file proofs stay, so cloud triage does not regress.
- Red first, using `bin/red-run` on a19dd11466 with a real bare remote as fixture (test-practices P2, P3, P7, P8):
  - (a) a local session with no role file holds the lease and pushes to roadmap: refused on main, allowed after;
  - (b) another holder, (c) lease free, (d) remote unreadable: each refused, and the case asserts the `roadmap-one-writer` name;
  - (e) control: a role-file triage session still passes;
  - (f) a cloud holder `session_X` with no tag passes;
  - (g) the page writer and the triage hold are proved locally.
- Records rewritten in place: `session-tiers` (:23, :51-52, a new "How a session takes a hat" line for N9), `lease` (the Built and Not built lines), the GLOSSARY triage row, the State line of debt `local-triage-tier-proof`.
- Deletes nothing. Cost: up to 4 git starts and a 10 s budget, only on a push that reaches the record branch.

**PR 2: hat leases prove the merge role (N16, the merge part of N14).**
- Files:
  - merge/merge.py `read_merge_record` (:8806), `local_role_allows_confirm` (:8861), the standing gates (:9408, :9550, :9557) and `MERGE_ROLES` (:8798-8800).
  - guard_merge.py `role_proof_hit` (:2136), `STANDING_HOLDERS` (:2032), `_unproved_confirm` (:2518), `RECORD_WRITER_TIER` (:2895).
  - Each takes a hat lease (shape in Q2) as proof, and stops reading the role file first.
  - The local standing merge keeps PR 3959's repo limit in place of the session link (Q3).
- Red first:
  - a lease holder's confirm needs `--head`;
  - a local coordinator that holds the lease merges only in its own repo;
  - PR 3959's remote-id cases carry over: a set `CLAUDE_CODE_REMOTE_SESSION_ID` must not lift the local gates;
  - control: a cloud batch runner with a tag still passes.
- `lane-step-dup` (A4.7) is unknown work; it may mean seeing local lanes. Its scope waits on P13, so I flag it rather than plan it.
- Records: `session-tiers` (:185-215), `standing-merge-grant`, `merge-confirm-repo`. Close PR 3959 as replaced.

**PR 3: the role file goes (N17).**
- Deletes: hooks/session_role.py, bin/claude-role and its .cmd, the role-file block in hooks/session_start.sh (:39-45), `self-role-claim` (both halves, guard_merge.py:2173-2360), `_local_role_proves` (:2443), merge.py `LOCAL_*` and its `local_judgement` callers, the cloud tag proof in `role_proof_hit` and `_own_role_proved`, and tests/guard/s13410-local-role.py.
- Lane handoff proof (A4.4-A4.8, as I read them): a session with no tags may push only its own `roadmap/outbox/&lt;branch-slug&gt;-handoff.md`. The diff rules of `_lane_handoff_holds` still apply.
- Tests: a removed case goes only with the code it tested (P9). Red first: a local lane with no tags pushes its own handoff; a cloud tag with no lease is refused on `merge --role`.
- Records: close debt `local-triage-tier-proof` (its retire check is a real push on Mac and Windows, P14); `session-tiers` Local sessions (:215-217); decision `lease` Not built. Close PR 3709 as replaced. The project-ops start steps and the session_start tier line tell the cloud trio to take leases (Q7).

**Agents and merge, for each PR.** Test author first, showing the red run on main. Then the builder, then the reviewer with `Guard or check: yes`. All Sonnet at most. No whole quick-lint run and no whole heavy suite. Up to 3 review rounds, with the net-value test at round 3 (`hold-unsafe-after-round-3`). A small fix gets a fix verifier (merge-practices M6). Merge through the merge tool on a clean head with a green run or a lane-lint PASS (M3). Read the whole file list (M4). Keep the output of every lease push (M5). New notes go in their own files (M7).

**Collisions.** PR 4250 touches merge.py 2978-3190; none of these PRs edits those lines. PR 4245 touches `main()` in guard.py and git_reads.py; neither is touched here. The `start-card-matcher` line in settings.json is not touched. PR 3286 shares no file but `session-tiers` (its :66 line). It is no gate here (Q8).

**Verdicts that move** (act: main, then new)
| Act | Main | New |
|---|---|---|
| Local push to roadmap by a lease holder with no role file | refuse | allow (PR1) |
| Push to roadmap, lease held by another, free, or unread | refuse | refuse; the reason names `lease take` |
| Cloud push to roadmap by a lease holder with no triage tag | refuse | allow (PR1) |
| Cloud push to roadmap with a tag and no lease | allow | allow until PR3, then refuse |
| Local Stop page-writer test or triage hold for a holder | never proved | proved: the hold is stricter, the page writer looser |
| Local confirm by a batch-runner lease holder with no `--head` | allow, unjudged | refuse (PR2) |
| Local launcher coordinator's confirm | refuse | lease: standing gates in its own repo (PR2) |
| Cloud `merge --role batch-runner` with a lease and no tag | refuse | allow (PR2) |
| Cloud `merge --role` with a tag and no lease | allow | refuse (PR3) |
| Starting `claude-role`, or `CS_SESSION_ROLE=x claude` | refuse | no rule; the variable proves nothing (PR3) |
| Local handoff-only push with no tags | refuse | allow (PR3) |
| `lease lift &lt;hat&gt;` by Claude, no override | allow | refuse if Q5 a |

**What stops a mistaken take.**
- Built today: one holder per lease (`take` returns `held`, lease.py:291), a visible holder (`lease show`), and the owner's lift.
- Every merge gate still runs: green head, review log on `--head`.
- No `autoMode.allow` entry covers `bin/lease`. So a cloud take goes to the classifier (verdict unknown), and a local take runs unasked in bypass mode.
- The owner ruled that "an agent itself can adopt the hat if the lock is free".
- Remaining risk: a lane takes a merge hat from a misread task (Q6).

**Questions for the owner.** None blocks PR1, which goes ahead meanwhile.
- **Q1. The notice prints on every merge** (merge.py:9079).
  - (a) The holder rebuilds the live file after each merge, which is the batch runner's job.
  - (b) Count the file fresh when it was read after the base's previous merge.
  - (c) Accept the notice between passes.
  - Recommend b. Departs from: merge.py:9079 `idle_lanes_after_merge`.
- **Q2. Shape of the merge lease.**
  - (a) One lease per hat per repo: coordinator, batch-runner, consultant.
  - (b) Any hat lease proves the standing role, and `lease/batch-runner` proves the batch merge.
  - (c) `lease/triage` proves every merge.
  - Recommend b. Departs from: `session-tiers`, which makes only triage one-holder.
- **Q3. Proof that a local standing merge is the session's own PR** (sheet item held for owner answer).
  - (a) The repo limit, as PR 3959 had it.
  - (b) A `Session:` line written at PR creation (the G20 pick).
  - Recommend a for now.
- **Q4. A local session with no hat** in the end state.
  - (a) Its confirm stays unjudged, as on main, so lanes still merge their own PRs.
  - (b) It needs a hat, as the cloud does.
  - Recommend a.
- **Q5. Fold into PR1 a guard that refuses `lease lift` without the override** (N8 is related, not ordered).
  - (a) Fold it in.
  - (b) Wait for N8.
  - Recommend a: once the lease is proof, a lift after a `held` reply is a likely mistake.
- **Q6. A mistaken take of a merge hat.**
  - (a) One holder, plus the merge gates, plus his lift is enough.
  - (b) A guard on `lease take &lt;merge hat&gt;` unless the brief names that hat.
  - Recommend a.
- **Q7. Tag removal in PR3.**
  - (a) Update project-ops and the session_start line so the cloud trio takes leases.
  - (b) Keep the tags as a second proof.
  - Recommend a. Departs from: the cloud start on main.
- **Q8. PR 3286** (26 files of agent-model-cap work).
  - (a) Leave it with N1 and the stale-drafts item.
  - (b) Close it.
  - Recommend a: it is no hats gate.
- **Q9. New gap: local lanes skip the lane checks** (`start_session` gives no tags).
  - (a) Give it its own step.
  - (b) Fold it into PR3.
  - Recommend a.

**Risks**
- P14: the ids on Windows. The retire check is a real roadmap push on Windows.
- Which id an agent's `lease take` records is unknown.
- P11: if a local session cannot build the live file, PR1 makes the notice clearable but not cleared.

Unstarted: PR2 and PR3 wait on PR1 (a real order). The background search was stopped with TaskStop, and nothing else is running. Read copies are in `C:\Users\SHIVAM~1\AppData\Local\Temp\claude\650500ca57419506\fcd74fd0-e16f-4087-8b1b-a1b41ce392eb\scratchpad\hatsplan-a19dd\`.
