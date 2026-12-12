# Hats code build, PR 2 (hat leases prove the cloud merge role): brief pointer and plan, for a refuter

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hats-pr2-brief.md

Read that brief file whole and follow it. It names the files to read first.

## Plan, word for word

**PR 2 plan: hat leases replace the tag as the cloud merge-role proof (checked at origin/main 32b1902b18)**

The change is guard-only, plus tests and records. `merge/merge.py` reads no tag, so PR 2 does not touch it. That is a simpler route than the plan's list, and it means PRs 4285 and 4308 cannot collide with it. The guard has two tag proofs. `role_proof_hit` covers `merge --role`. The cloud branch of `_unproved_confirm` checks the repo against the `cs-repo` tag. Both need the lease, or a cloud runner that holds the lease but no tag still gets refused at `--confirm`.

**Premises**
- P1 [notes] The four merge.py sites (`read_merge_record`, `local_role_allows_confirm`, the standing checks, `MERGE_ROLES`) read the cloud tag. Source: brief item 1. **Fails.** `read_merge_record` (merge/merge.py:8947) reads `state/merge-role.json`. Only `write_merge_role` (:9014) and the roster hook (hooks/own_session.py:428) write that file. merge.py has no tag read. The tag is read only by guard_merge.py `role_proof_hit` (:2191-2228) and `_unproved_confirm` (:2538-2590, the `cs-repo` proof).
- P2 [read] PR 1's reader `_lease_proves` (hooks/guard_merge.py:3067) is the one home to reuse. **Holds**, but its check at :3071 lets only triage through, so it must widen. Its docstring says "the payload's id, never the environment id" (:3068).
- P3 [read] In the cloud, `lease take` records `session_X` from `CLAUDE_CODE_REMOTE_SESSION_ID` (hooks/lease.py:84-89 through override.py `session_id_in` :1093). `role_proof_hit` finds its own record by the same variable (`remote_session_id`, guard_merge.py:2208). **Holds.** The two ids match by construction. Whether the cloud hook payload id equals `session_X` is **unknown**: decision `lease`, known gap (c), lease.md:29 names the measure.
- P4 [notes] An agent of a cloud session that runs `lease take` records its parent's id. **Unknown.** It holds only if the agent's shell carries `CLAUDE_CODE_REMOTE_SESSION_ID`. Measure: in one cloud session, have an agent and its parent each print that variable and compare.
- P5 [ruling] "A lease proves the local merge right too, and the role file goes entirely". The owner's answer: "this is pretty much right. note that merges/ci/lint are the scope of the consultant above you" (owner, 22:35 CST 2026-11-24; decision `lease`, lease.md:12). **Holds.** PR 2 builds the cloud half only, as the brief scopes it.
- P6 [ruling] 96b: "Any hat lease proves the standing role, and `lease/batch-runner` proves the batch merge". The owner answered "this shd be fine" (09:26 CST 2026-12-04, NO HOME YET). **Holds.** It is open to two readings; see A3.
- P7 [read] The relayed-yes path needs no code change. **Holds.** In the cloud, `merge/cloud_allow.json` allows `merge * --confirm` without the classifier (session-tiers.md:189). `relayed_head_holds` reads no role. Only the classifier text in settings.json:114-116 and the `.claude/CLAUDE.md` Relayed yes bullet (:26-33) name the tags; see Q2.
- P8 [notes] Q6 still holds on today's code ("one holder, plus the merge checks, plus the owner's lift"). Source: the plan. **Fails for PR 2.** No cloud runner takes its lease until PR 3 (session_start.sh:65 still assigns roles by tag), so `lease/batch-runner` sits free in every repo, and "one holder" stops nothing. The merge checks still run: `--head` is required (merge.py:9582), and green head and review log are checked. The owner's lift still works. See Q1.
- P9 [read] Decision `standing-merge-grant` names no tag. Its lines 13-15 name the recorded role. **Holds.** It needs no edit.

**Acts, in order** (decisions `test-practices` P2, P3, P7, P8, P12 and `merge-practices` M3-M6 apply)
1. **Test author** (tests/guard/s13410-local-role.py). s13410 already reads s13406's `ROLE_ENV` and `role_path` (:70, :545), so it loads after s13406. Put the new section after :548. Add a lease-name parameter to `lt_lease_clone` (:73; it hard-codes `LT_LEASE_NAME`, :57) rather than copying it. Cloud cases must set `CLAUDE_CODE_REMOTE=true`, because `ROLE_ENV` lacks it (s13406:674). Run each red case alone with `bin/red-run` on 32b1902b18. Each fixture origin is a real bare repo.
   - Red (main refuses, new code allows), with no `cs-build` tag:
     - R1: a cloud holder of `lease/batch-runner` runs `merge --role batch-runner`.
     - R2: a cloud holder of `lease/coordinator` runs `merge --role standing`.
     - R3: a cloud holder of `lease/batch-runner` runs `merge 12 --confirm --head &lt;sha&gt;` in the lease's checkout. No `cs-repo` tag names that repo.
   - Refused on both:
     - the lease is held by another session, free, given back, or unreadable (`missing`);
     - R3 with the lease held in another repo's checkout;
     - a `set_session_tags` call after the record, with the lease held (as PR 1's :545 case);
     - each refusal lacks `lease take` and `--role` (rule `git-remedy-never-names-target`).
   - Controls:
     - the existing s13406:1103 `role_allow("a batch runner records batch-runner")` is unchanged. It runs in `cwd=NOGIT`, so it reads no lease, and neither do the other 5e and 5h cases.
     - A local session with `CLAUDE_CODE_REMOTE_SESSION_ID=cse_ROLEOWN01`, no `CLAUDE_CODE_REMOTE`, and the lease held by `session_ROLEOWN01`: `merge --role batch-runner` is refused, and a confirm with `CS_SESSION_ROLE` set and no role file is refused. Both are refused on main and after.
   - Cost pin, modelled on `lt_cost_check`: at most 4 lease git starts for R1, and none when a tag proves the role.
   - Trailers: `Case: new: none covers a hat lease proving the cloud merge role` (and `... the cloud merge repo` for R3).
   - Done when: each red case fails for its named cause on 32b1902b18, and the controls pass there.
2. **Builder** (Sonnet). Files: hooks/guard_merge.py and hooks/guard.py:3248.
   - Widen `_lease_proves(names, holder, root, budget)`. Read with one `lease.tips` (one `ls-remote`), then `record_of` only for the hat names present, all under one 10 s deadline (lease.py:189, :203).
   - `role_proof_hit` gets defaults `cwd=""` and `session_id=""`. Its only caller is guard.py:3248, found by grep across the tree.
   - The new lease arm runs only when `is_cloud()` (guard_core.py:38) and the tag did not prove the role:
     - `batch-runner` reads `lease/batch-runner`;
     - `standing` reads the `STANDING_HOLDERS` names (:2087).
   - The checkout comes from `dir_before_segment` (as in `_unproved_confirm`).
   - The cloud arm of `_unproved_confirm`: when no `cs-repo` tag names the repo, a hat lease on the target checkout's origin, held by `remote_session_id()`, proves it. That needs the directory `_merge_target_repo` already computes.
   - Pass `remote_session_id()` as the holder: it is P3's matching source. Fix the :3068 docstring. PR 1's triage call keeps the payload id.
   - Add `lease show batch-runner` as a way to find the runner to `ROLE_REASON` (:2090). It must never name `lease take`.
   - Done when: the act 1 cases go green, and the existing merge-family cases still pass.
3. **Records**, rewritten in place in the same PR:
   - session-tiers.md:
     - :23: the two "Not built" sentences (a lease for other hats; a one-lane session's `--role`) become "built in the cloud; local not built".
     - :51 becomes `lease take &lt;hat&gt;`.
     - :186 and :196 glosses: "tag or hat lease".
     - :187: the consultant's batch-runner hat is built in the cloud.
     - :192 Proof: add the lease sentences and their cost.
   - lease.md: :12 and :25 (the merge-role lease is built for the cloud; local and role-file removal are not); :15 and :22 cost and Built; gap (c) notes that the merge arm uses the env id.
   - merge-confirm-repo.md:21: add the lease proof.
   - No edit to standing-merge-grant (P9), `.claude/CLAUDE.md`, or settings.json (Q2).
4. **Review** (Sonnet, with `Guard or check: yes`), up to 3 rounds (`hold-unsafe-after-round-3`). A small fix gets a fix verifier (M6). Merge through the merge tool on green or a lane-lint PASS, with a clean merge (M3).

**Verdict table** (main, then new). No main allow becomes a refusal.

| Act (cloud unless named) | Main | New |
|---|---|---|
| `--role batch-runner`, holds `lease/batch-runner`, no tag | refuse | allow |
| `--role standing`, holds a coordinator, triage or consultant lease, no tag | refuse | allow |
| `--confirm` in repo R, no `cs-repo` tag for R, holds a hat lease in R | refuse | allow |
| A lane-tagged session that holds `lease/batch-runner` runs `--role batch-runner` | refuse | allow (Q1) |
| A consultant holds `lease/batch-runner` | refuse | allow (builds session-tiers.md:187) |
| Lease held by another, free, given back, unreadable, or not run from a checkout | refuse | refuse |
| Lease only in another repo, then `--confirm` in R | refuse | refuse (the merge-confirm-repo incident, merge-confirm-repo.md:11) |
| Tag, no lease | allow | allow |
| Local session with the remote id variable set | refuse / unjudged | unchanged (`is_cloud` check) |
| `--role lane --step` | tag | tag (out of scope) |

Mistakes a new allow could let through: a lane, misreading its task, takes `lease/batch-runner` and merges other people's PRs that are green and reviewed. A `lease take` in the cloud goes to the classifier, whose verdict is unknown: no `autoMode.allow` entry names `bin/lease`.

**Cost**
- `--role`: once per start or resume, and only when the tag fails. `lease/batch-runner` costs at most 4 git starts. Standing costs at most 1 plus 3 per present lease. Both stay inside a 10 s budget.
- `--confirm`: once per merge, and only when no `cs-repo` tag names the repo. At most 13 starts, in one 10 s budget. A tagged runner pays nothing.
- An unread remote raises `lease.Unknown`, which reads as no proof, so the call is refused unless a tag proves it (decision `lease`, :13). The clause fails closed (:2226), and the read takes at most 10 s against the guard's 600 s limit.

**Collisions**
- PR 2 touches guard_merge.py at about :2083-2230, :2538-2590 and :3064-3080, and guard.py at :3248.
- PR 4282 (run-cancel guard) touches guard_merge.py :79-466, guard.py :507-730 and settings.json:321. No overlap.
- PR 4285 (ready-rebuilds-pages) touches merge.py and `.claude/CLAUDE.md`:40. PR 4308 (lane-lint PASS post) touches merge.py only. PR 2 touches neither file.
- PR 4263 (scoped override) rewrites override.py, which PR 2 imports. A grep of its hunks found no `remote_session_id`, `session_id_in` or `LANE_ENV`, so the risk is low but not proven.
- No order is needed.

**Out of PR 2, so nothing is dropped silently**
- The local half: the `--head` refusal, the own-repo limit, Q3.
- The role file, `bin/claude-role` and `self-role-claim`: PR 3.
- Removing the tag proof and having cloud runners take their leases at start: PR 3, the plan's Q7.
- The "pass is owed" notice: the plan's Q1.
- `lane-step-dup`: the plan's Q9.
- A guard on `lease lift`: the plan's Q5.
- The lane role (`cs-step` tags).
- The roster's standing-role file (own_session.py:428).
- The triage proof's cloud id, decision `lease` gap (c).

**Questions for the owner** (none blocks PR 2)
- **Q1. A lane takes a merge hat by mistake.**
  - Goal: a lane cannot gain the batch merge from a misread task.
  - Problem: in PR 2 every `lease/batch-runner` is free, so "one holder" stops nothing (P8). Stake: a lane merges other people's green, reviewed PRs.
  - Based on: [read] session_start.sh:65, merge.py:9582.
  - Departs from: 96b ("any hat lease proves") — a session tagged `cs-build:lane` gets no merge proof from a lease.
  - (a) Exclude lane-tagged sessions. The tags are already read, so it costs nothing. Gain: closes the mistake. Lose: a coordinator-started lane cannot wear the runner hat, so it hands its PR to the runner, as today.
  - (b) Accept the risk until PR 3. Gain: 96b exactly as worded. Lose: the hole stays open for PR 2's life.
  - Recommend a.
- **Q2. The grant text names tags.**
  - Goal: a lease-holding runner is covered by the Relayed yes grant.
  - Problem: settings.json:114-116 and `.claude/CLAUDE.md`:26-33 say "tagged `cs-build:...`". Stake: only the classifier reads this text. The shim's confirm is allowed by `cloud_allow.json` anyway.
  - Based on: [read] session-tiers.md:189.
  - Departs from: the grant text on main — "tagged X" becomes "tagged X or holding `lease/X`".
  - (a) Reword in PR 3, when the tags go, after PR 4285 merges. Gain: one change to the grant. Lose: until then, the text does not name a lease-only runner.
  - (b) Reword now. Gain: the text matches the code at once. Lose: it touches the line PR 4285 edits.
  - Recommend a.
- **A3. Ambiguity, defaulted.** "Any hat lease proves the standing role" might include `lease/batch-runner`. PR 2 keeps main's `STANDING_HOLDERS` set (coordinator, triage, consultant). Departs from: nothing. The batch-runner role is wider than standing anyway, so little rides on this.

No background task was started, so there was nothing to stop with TaskStop. To check open PRs, I fetched their heads into FETCH_HEAD and wrote no files.

Files: `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\lease.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\tests\guard\s13410-local-role.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\tests\guard\s13406-merge.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\session-tiers.md`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\lease.md`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\merge-confirm-repo.md` (all read at origin/main).

Compass code belongs in a Compass GitHub organization repo. For one, contact IT at https://compassdatacenter.sharepoint.com/sites/IT.
