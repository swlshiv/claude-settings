# Hats part 3: the role file goes (N17), Plan agent opus, 18:38 CST Dec 5

## Brief, word for word

Plan PR 3 of step:hats-code-build (owner build order 19:24 CST Dec 3, 2026): "the role file goes (N17)". Read only; write no file. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (main at origin/main; read files there, never edit).

Read first, in this order:
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hats-code-build-plan.md, the section "PR 3: the role file goes (N17)" and questions Q2, Q5, Q7, Q9 (and the plan's refuter file hats-code-build-plan-refuter.md).
- hats-pr2-picks.md, hats-pr2-round1.md and hats-pr2-tests-report.md in the same folder. Find finding F7 from PR 2's review: PR 3's brief must close F7. Find F8 to F12 too (they go to a separate notes PR; say which, if any, PR 3's deletes make moot).
- Owner rulings: 96b (09:26 CST Dec 4, "this shd be fine": any role lease proves a standing session; only lease/batch-runner proves the batch merge); 104b (22:33 CST Dec 4, "approved": no lane exclusion, the hole stays open until part 3).
- Current code, since PR 1 (PR 4285-era) and PR 2 (PR 4335) merged: hooks/guard_merge.py (`self-role-claim`, `_local_role_proves`, `role_proof_hit`, `_own_role_proved`), hooks/session_role.py, bin/claude-role(.cmd), hooks/session_start.sh role-file block, merge/merge.py `LOCAL_*` and `local_judgement`, tests/guard/s13410-local-role.py, decisions session-tiers and lease, debt local-triage-tier-proof. Line numbers in the plan are from Dec 3; re-find each by symbol.

Deliver: (1) which plan premises still hold on today's main and which fail, with file:symbol; (2) the exact delete and change list for PR 3, by file and symbol; (3) which of Q2, Q5, Q7, Q9 PR 3 needs ruled before it can build. For each, say whether an owner ruling already answers it, and cite the ruling, or whether it must go to the owner, stated as one question with options; (4) the red tests a test author writes first, extending existing cases where they exist; (5) risks: what could lock out a cloud standing session or a local session after the deletes. Keep it to 60 lines or fewer, big rocks only.

## Plan, word for word

PR 3 can't be built from the Dec 3 delete list as written. The list deletes the lease tests along with the role-file tests. It removes tag proofs that cloud lanes and cloud triage still rely on. And none of its deletes closes F7, PR 2's open finding. One question for the owner (Q7, plus the follow-up to ruling 104b) blocks the merge. Q2, Q5 and Q9 are answered or need no owner. Read at origin/main 60af760efa.

**1. Plan premises on today's main**
- **P1 fails.** The guard no longer proves triage only by tag or role file. PR 1 added a lease arm (hooks/guard_merge.py `_own_role_proved` :3208-3229).
- **P7 fails.** The lease is now read as proof: the triage proof and the cloud merge arms (`_lease_proves` :3182, `role_proof_hit` :2283, `_unproved_confirm` :2691).
- **Hold:** P2 (`session_role.py` `write` is the only role-file writer), P3 (merge.py `LOCAL_MERGE_ROLES` :9182 and its use at :9821), P10 (`own_session_link`).
- **P9 holds as recorded:** decision `lease` line 13 quotes the owner, 22:35 CST Nov 24: "a lease proves the local merge right too, and the role file goes entirely".
- **P14 is still unknown:** whether the hook id equals `CLAUDE_CODE_SESSION_ID` on Windows.
- **"Delete tests/guard/s13410-local-role.py" fails.** The file now holds PR 1's and PR 2's lease cases and both cost pins (`lt_lease_clone`, `HB_*`, `HS_*`, `hat_case`, `lt_cost_check`, `hat_cost_check`). Trim it instead.
- **"Remove the cloud tag proof in `role_proof_hit` and `_own_role_proved`" fails against the order.** Sheet item N17 says only "the cloud tag merge proof goes". The triage tag proof is not a merge proof. The lane tag proof cannot go, because no lease proves `--role lane` (session-tiers, "Lane role").
- **F7 is not reached by the delete list.** It lives in the cs-repo tag arm of `_unproved_confirm` (:2686-2688), and merge.py checks only that a role was recorded (:9819).
- **The local handoff item needs only a caller change.** `_lane_handoff_holds` (:3299) already takes the slug from the `lane/&lt;slug&gt;` branch. The gate to change is in `record_writer_hit` (~:3390, `tags is not None and LANE_TAG in tags`).

**2. Delete and change list**
- **Delete outright:**
  - hooks/session_role.py, bin/claude-role and bin/claude-role.cmd.
  - The role-file block in hooks/session_start.sh (~:39-48).
  - `self-role-claim`, both halves (guard_merge.py :2325-2530), its guard.py calls (:3085, :3288) and the import at :734-736.
  - `local_session_id` and `_local_role_proves` (:2595-2608), `LOCAL_ROLE_TIERS` (:2166), the local branch of `repo_proof_hit` (:2627-2633) and the `local_session` path in `_unproved_confirm`.
  - merge.py `LOCAL_ROLE_REFUSAL` and `local_role_allows_confirm` (:9241-9255), and the check at :9821.
  - The `CS_SESSION_ROLE` flag in hooks/start_session_audit.py (`ROLE_ENV_KEY`).
- **Swap, not delete:** the local branch of merge.py `read_merge_record` (:9195-9199) reads `lease/batch-runner`, held by `CLAUDE_CODE_SESSION_ID`, where it read the role file. This keeps today's local `--head` refusal (:9823), the pre-join mode (:9800) and the train hint (:3972) (`building-port-keeps-behaviour`; owner ruling 22:35 CST Nov 24). A local session without the lease still merges unjudged, as with no role file today.
- **Close F7 (recommended home: merge.py).** At a cloud `--confirm` whose recorded role is batch-runner, refuse unless `lease.holds(root, "origin", "batch-runner", sid)` is true. merge.py is the one reader of merge-role.json; the guard never reads it.
  - Do not apply this to standing. The roster writes that file at start (session_start.sh :290, own_session.py `sync_standing_merge_role`), so a lease check there would lock out roster-proved standing sessions.
  - The other home is the guard, which matches PR 2's pick 2. It would add a second reader of the file.
- **Change `role_proof_hit`:** drop the tag arm for batch-runner and standing (:2307-2309, and the batch-runner part of :2310). Keep the lane arm (cs-build:lane, cs-step, cs-repo), `lane_ready_hit` and rule `lane-step-dup`.
- **Change `record_writer_hit`:** a local session with no tags may push its own `roadmap/outbox/&lt;slug&gt;-handoff.md`. This is N17's lane handoff proof; the diff rules stay.
- **Wiring, or CI goes red:**
  - .github/workflows/checks.yml :1330; lint/test_windows_split.py :196; lint/test_guard_inputs.py :131; hooks/guard-set.txt :39; .github/scripts/ci-scope.sh and lint/test_ci_scope.py.
  - lint/test_refusal_route.py :40 (it asserts `LOCAL_ROLE_REFUSAL` is reachable).
  - merge/test_merge.py: the drift test at ~21609 and the rule (c) cases at ~33264-33349.
  - hooks/test_session_role.py, lint/test_claude_role.py, tests/guard/s13411-resume-role.py, the role case in s38500, and the role cases in hooks/test_session_start.py (~3210).
  - The role-file helper in hooks/test_local_time.py (~1894). `map.config.json` exists, so the map changes with each deleted file.
- **Records:**
  - Rewrite in place: session-tiers "Local sessions", Known limits, `self-role-claim`, Cloud merge proof and the 104b line; lease lines 13 and 28; the merge.py `--role` help (:295-301); the guard.py rule docs.
  - Close debts `local-triage-tier-proof` and `self-role-claim-false-alarms`.
  - Notes: F10 and F11 sit in this text, so fold them in. F8 and F9 stay notes. F12 is partly fixed by the session-tiers rewrite; the `HAT_*` names and two notes stay for the notes PR.

**3. Q2, Q5, Q7, Q9**
- **Q2 is answered.** Ruling 96b (09:26 CST Dec 4, built in PR 2) settles the cloud side. The owner ruling at 22:35 CST Nov 24 (decision `lease` line 13) settles the local side.
- **Q5 is answered in substance.** Decision `lease` line 12 (owner, 22:35 CST Nov 24): a lift is "a typed override followed by the tool's lift". It is no code dependency for PR 3. A session can take it as its own small PR after a consult.
- **Q9 needs no owner ruling.** PR 3 builds only N17's handoff proof. The rest of the local lane checks (`lane-step-dup` and others) is a separate step, which can be undone.
- **Q7 goes to the owner.** I found no ruling (bounded grep of the ledger). Question: how far does PR 3 take the tag out of the cloud start?
  - **(a) Recommended:** remove only the batch-runner and standing tag merge proofs. Keep tagging at start, so the `autoMode.allow` entries keyed on `cs-build:*` tags and the CLAUDE.md grants still match. Add `lease take &lt;hat&gt;` to the project-ops start steps and the session_start tier line. Plain takes by coordinator and consultant count as standing, so they do not expire (decision `lease` line 10).
  - (b) As (a), and remove the triage tag proof too. Departs from: the N17 text.
  - (c) Keep the tags as a second proof, and PR 3 deletes only the role file.
- **104b follow-up for the owner.** The owner accepted the hole "until part 3", and nothing in PR 3 closes it: a lane can still take a free lease. Options:
  - **(a) Recommended:** a session whose own record carries cs-build:lane gets no lease proof.
  - (b) Rule that the hole is closed by the hats model: one holder per lease.
  - (c) A guard on `lease take &lt;merge hat&gt;`.
- **Meanwhile:** the test author can start on the deletes, the local swap and F7, which do not depend on these answers.

**4. Red tests first** (decision `test-practices`: P2 red first, P3 red for the named cause, P12 extend before add)
- **F7:** in merge/test_merge.py's cloud role-check tests, a recorded batch-runner with the lease given back, and one with it lifted. Allowed on main, refused after.
  - Also re-point the s13410 "revoke" cases (`HAT_ROLE_FILE` with `HB_GIVEN`/`HB_LIFTED`) to a transcript that carries `cs-repo:o/r`. The round 2 reviewer found nothing reads their current config.
  - Control: s29942 `TX_A` (a lane's confirm) stays allowed.
- **Tag proof:** re-point the s13410 controls "tag-only runner with no lease" and "with another's lease" from allow to refuse (the N17 order). The lane tag cases stay green as controls.
- **Local swap:** re-point the rule (a) cases in test_merge.py (~33264) to a lease held by `CLAUDE_CODE_SESSION_ID`: a confirm with no `--head` is refused. Control: no lease reaches the host unjudged.
- **`CS_SESSION_ROLE` set with no file:** refused on main (rule c), allowed after.
- **Local handoff:** extend the lane-handoff case. A session with no tags on `lane/&lt;slug&gt;` pushes its own handoff file: refused on main, allowed after. Any other path stays refused.
- **If 104b (a):** re-point the existing 104b lane case in s13410 from allow to refuse.

**5. Lockout risks**
- **Cloud batch runner:** once its tag arm goes, `lease take batch-runner` is its only proof, and the cloud classifier's verdict on that take is unmeasured (session-tiers :278). Measure it in a cloud session before merge. The Haiku probe grant does not cover this.
- **Cloud standing sessions:** keep the roster-written merge-role.json working. A standing lease re-check, or losing cs-repo tags, would lock them out of their own confirm (F9).
- **Local triage on Windows:** with the role file gone, the lease is the only local triage proof. If the hook payload id differs from the env id (P14), local triage is locked out. Run the debt's retire check, a real roadmap push on Windows, before merge.
- **Live sessions:** local sessions started with `claude-role`, and Desktop sessions with `CS_SESSION_ROLE` set (session-tiers :219), lose their proof silently at merge. Each must run `lease take &lt;hat&gt;`; no relaunch is needed. Tell them at merge.
- **Cost:** each local merge-tool run that reads the role adds up to 4 lease git starts (10 s budget). A failed read counts as no role, which means unjudged, not locked out.

**Input Needed:** Q7 and the 104b follow-up, above.

**Next:** I did not read PR 3709's state, because the brief named no `gh` call. I found no reader of `session-roles` in settings.json or frozen-path, so how frozen-path covers that folder is unknown. I started no background tasks.

## Refuter (opus) 18:43 CST Dec 5: REVISE
Key points: F7's merge.py fix locks out today's tag-proved cloud batch runners until the tag proof goes and start steps take leases, so it ships with the tag removal, not before. F7 is half closed (a lease-proved standing role can give the lease back and still confirm by cs-repo tag): record how the role was proved, or name a debt. Q7 is unanswered (open sheet line 148). Q7(a)'s premise fails: decision lease line 10 names only triage and batch runner as standing; coordinator/consultant expiry is an open owner question (lease.md:25; done sheet PR 4335 entry): fold it into Q7. The 104b follow-up is the Dec 3 plan's Q6 (hats-code-build-plan.md:123-126), never ruled; its option (a) departs from the owner's 11:16 Nov 24 words "an agent itself can adopt the hat if the lock is free" (session-tiers.md:50). Local swap: no consultant order cited; simpler is to delete the local branch (every local session merges unjudged). SPLIT: PR 3a (no Q7): delete session_role.py, bin/claude-role(.cmd), the session_start.sh role block, self-role-claim, _local_role_proves, the local branch of repo_proof_hit, merge.py LOCAL_*, the CS_SESSION_ROLE flag; add the local handoff proof; close debt self-role-claim-false-alarms. PR 3b (after Q7, expiry, Q6): drop batch-runner/standing tag proof, F7, lease take in start steps, the 104b fix. Missed lockouts: cloud batch runners re-run `merge --role batch-runner` at each resume (session_start.sh:65); off-roster cloud standing sessions need a lease after 3b (one holder per repo); merge.py finds the checkout root after the role checks (merge.py:9826), so F7's lease read must move.

## TAKEN 18:45 CST, the Sim Manager's pick, not an owner ruling
Split as the refuter says. PR 3a now, with the local swap kept IN 3a: the owner's ruling quoted in decision lease line 13 (22:35 CST Nov 24, "a lease proves the local merge right too, and the role file goes entirely") orders it, and it keeps today's local `--head` refusal and pre-join mode for a batch-runner holder (rule building-port-keeps-behaviour); the refuter's delete route changes that verdict. PR 3b waits on three owner questions, asked together: Q7 (how far tags leave the cloud start), coordinator/consultant lease expiry, and Q6 (lane adopting a free hat lease, with his 11:16 Nov 24 words cited). F7's half-closed standing gap becomes a debt filed with 3b.
