# Hats PR 2 plan: refuter report

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hats-pr2-plan.md

## Plan, word for word

**Verdict: revise.** The plan's main finding is right: merge.py reads no tag, so the change belongs in the guard only. But one premise fails, Q1 does block PR 2, and the new allow path has no legitimate user until PR 3.

**Extra parts in the input:** none from the orchestrator. The brief came as a file path, not inline word for word. I read it at `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hats-pr2-brief.md`. The plan's closing lines about TaskStop, the IT reminder and the file list are the planner's own text, not notes. All reads were at origin/main 32b1902b18, the same commit the plan used.

## 1. Premises

- **P1 holds** (the plan's own correction to the brief). merge.py has no tag read. `read_merge_record` (merge/merge.py:8947) reads `state/merge-role.json`, and only `write_merge_role` (:9014) writes it. The only tag reads are in `role_proof_hit` (hooks/guard_merge.py:2191) and the cloud arm of `_unproved_confirm` (:2580-2586).
- **P2 holds.** `_lease_proves` (:3067) has one caller, `_own_role_proved` (:3101). `lint/report_guard.py` (:1843, :4009) calls only `_own_role_proved`, whose signature stays the same. So no file is missing from act 2.
- **P3 holds.** Both ids come from `session_id_in` through the cloud session-id variable (override.py:1093-1103, lease.py:84-89).
- **Unstated premise, holds by analogy.** A cloud push to `refs/heads/lease/*` gets through the proxy: GitLock pushes `refs/heads/merge-lock/*` there (merge.py:7022, measured).
- **P8 fails in a second way.** The plan says "the owner's lift still works". It does not stop a session that has already recorded its role:
  - The lease would be read only at `merge --role`. After that, the merge tool's confirm trusts the role file (merge.py:9578), and the guard's confirm arm checks only the repo.
  - So a lane that takes `lease/batch-runner`, records the role, and is then lifted or gives the lease back can still confirm in any repo its `cs-repo` tag names.
  - For the same reason, the table row "given back → refuse" is true for `--role` only, not for `--confirm`.
  - Tags have the same staleness today. But in the lease model, lift and give back are the designed ways to remove a holder, so the plan and records must not claim they revoke. Either re-read the lease at confirm when no `cs-build` role tag proves the role, or state the limit in the table and in lease.md.
- **P6 holds, but 96b has no home.** The 96b ruling (owner, 09:26 CST Dec 4) is "NO HOME YET". Act 3 does not file it, yet this PR's work rests on it (rule `output-answer-has-a-home`). Filing it also makes act 4's review cover a record that files an owner ruling.

## 2. Simpler route

- **`role_proof_hit` does not need `dir_before_segment`.** It iterates through `_nested_segments`, which gives no segment index or `ends`. The role file is not per repo (merge.py:8945). The cloud allow rule allows only the bare `~/.claude/bin/merge --role batch-runner` (merge/cloud_allow.json). So read the lease in the hook's `cwd` toplevel. What it gives up: a `cd X &amp;&amp; merge --role` reads the session's own repo. That costs nothing, because the role covers every repo anyway.
- **The confirm arm should read the lease that matches the role.** "Any hat lease in R" lets a session whose role a tag proved in repo A take the free `lease/triage` in repo B and confirm there. Reading only `lease/batch-runner` for a batch-runner confirm closes that, and the cost drops from at most 13 git starts to at most 4. If the plan keeps "any hat", it should say why.
- **Drop the `session_id=""` parameter on `role_proof_hit`.** Act 2 passes `remote_session_id()` as the holder, so nothing reads it.

## 3. Gaps

- **Q1 blocks PR 2.** Owner-started lanes carry the `cs-build:lane` tag (the tier line in hooks/session_start.sh, around line 64). If Q1(a) excludes lane-tagged sessions, act 3's rewrite of session-tiers.md:23 ("a one-lane session's `--role`" becomes "built in the cloud") is false for those sessions. Q1's answer changes both the code arm and the record text. The plan must write both branches, or wait for Q1.
- **No legitimate session reaches the new allow.** By the plan's own P8, no start path takes a lease, and the tier line tells only tag holders to run `--role`. No allow entry names `bin/lease` (I grepped settings.json and cloud_allow.json and found none), so the classifier's verdict on a cloud `lease take` is unknown.
  - So PR 2's only new reachable path is a session improvising the take, which is exactly the misread-lane case in Q1.
  - The records should say "guard arm built; nothing takes the lease until PR 3".
  - Name the measure: in one cloud session, run `~/.claude/bin/lease take batch-runner` and record the verdict.
  - Another route that restores the "one holder" protection: in this PR, have the tagged batch runner take `lease/batch-runner` at start (session_start.sh). That adds an act, but then a lane's take fails against a live holder.
- **Where the lease arm sits.** On main the whole proof sits inside `if own_id and transcript:` (guard_merge.py:2210). A lease-only cloud session may have no `get_session` record at all, so the lease arm must run outside that block. R1's fixture should have no `get_session` result in its transcript, so an arm in the wrong place goes red.
- **No unneeded act otherwise.** The test anchors check out: s13410 at :57, :70, :73 and :544, and s13406 at :674 and :1103.

Files: `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\session_start.sh`, `C:\Users\ShivamSemwal\Clones\claude-settings\merge\cloud_allow.json`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\lease.md`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\session-tiers.md`.

I started no background tasks.
