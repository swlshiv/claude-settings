# Hats part 2 (PR 4335): round 1 review report

## Brief, word for word

Round 1 of 3
Review draft PR 4335 in swlshiv/claude-settings (branch hats-lease-merge-role, head 734f9d790a; confirm the full head sha by REST). Guard or check: yes (it changes what the merge-role guard allows in the cloud). Fetch the branch and read by `git diff origin/main...FETCH_HEAD`; switch no branch; edit nothing.
Context files, read whole (the fourth wins where they differ; they are the Sim Manager's working files, not rulings, except the quoted owner words): C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hats-pr2-brief.md, hats-pr2-plan.md, hats-pr2-refuter.md, hats-pr2-picks.md. Governing decisions on the branch: session-tiers, lease, merge-confirm-repo, guard-guards-mistakes-only.
Owner rulings: 96b, 09:26 CST Dec 4, 2026: "this shd be fine" (option 96b: any role lease proves a standing session; only the batch-runner lease proves the batch merge). 104b, 22:33 CST Dec 4, 2026, quoting option 104b ("104b: 96b exactly as worded, risk accepted until part 3. Gain: no narrowing of your ruling. Lose: the hole stays open for as long as part 2 is live without part 3."): "approved".
What the PR claims: in the cloud, a session with no proving tag proves `--role batch-runner`, `merge <pr> --confirm` and `--ready` by holding lease/batch-runner at the checkout (the -C target or cwd), and `--role standing` by holding a standing holder lease; the lease is read at each call; an unread remote is no proof; a session tagged after its record gets no lease proof; the tag stays a second proof; nothing local changes; merge/merge.py is untouched.
Hunt bypasses and false alarms; do not replay passing runs (the red runs are in the test commits' `Red-run:` trailers; the builder's merge-family run was 935 of 935). Judge:
1. Safety holes against main, counting only an act Claude could write by mistake or from a misread task: any path where a cloud session that main refuses or asks about is now allowed without holding the right lease (wrong checkout read, a lease of another repo, a stale or lifted lease, a holder id that is empty or shared, a local session reaching the cloud arm, `is_cloud()` wrong, the lease arm running for a session `tagged_after`). Name file and line.
2. Does the lease prove more than the rulings say? `--ready` shares the confirm arm (the Sim Manager's pick): is that wider than "only the batch-runner lease proves the batch merge"? The record-writer found the standing arm reads three leases and not lease/batch-runner, though 96b says "any role lease proves a standing session": is that a gap against his words that this PR must close, or a note?
3. False alarms: any act main allows that is now refused (tests/guard/s29942 TX_A must stay allowed; a tag-proved runner; triage's own role proof through `_own_role_proved`).
4. Cost: lease git starts per call inside the 10 s budget; what a slow or failing remote does (must be no proof, never a hang past the hook budget).
5. Tests in tests/guard/s13410-local-role.py: can each new case go red for its named cause; is any assert unable to fail; is the cost pin real?
6. Records: do session-tiers, lease and merge-confirm-repo quote the two rulings exactly, mark the picks as picks, name the hole in 104b's words, and state only what the code does? The record-writer says pick 2's wording ("no cs-build role tag") differs from the code (the confirm lease read is gated on a cs-repo tag) and pick 5 voids the arm only after a get_session record: check both against the code and say which is right.
7. Scope: anything beyond the rulings and the picks file; any refusal text that names `lease take` or `--role`.
You may run single cases through `verdict` where a point needs it. Do not run whole hooks/test_guard.py, hooks/test_feedback_inbox.py, hooks/test_handoff_wave2.py, the scope detector suite, merge/test_merge.py, or the full cheap-lints run in any form: the owner's rule for every agent; it wins over a general contract line and over your own definition's line.
Report in 25 lines or fewer: PASS or FAIL first; the full head sha; each numbered point in one or two lines with file and line; then findings F1.. each marked blocking or nit, each as a debt or a note with a slug of 32 characters or fewer.

## Plan, word for word

FAIL, round 1 of 3, claude-haiku-5-5. Head 734f9d790ab5f27f5ac80daf63285173eeba9344 (REST; base aa9d1845e0). Guard or check: yes.

1. Holes: none beyond 104b's accepted lane-holder hole. The lease arms run only in the cloud (guard_merge.py:2270; :2644, reached only via repo_proof_hit's cloud call at :2587). `tagged_after` gates both arms. Empty or malformed ids give no holder (override.py:1101-1103). Released or lifted records prove nothing (lease.py:119-127, holds at :209). Confirm uses the target checkout (:2639-2644), so a cwd lease does not confirm elsewhere.
2. `--ready` (:2644) is no wider than main's cs-repo gate. merge.py:9562 says it merges nothing and takes no lock. Note only. The standing arm is narrower than 96b, not wider (:2233): F1.
3. False alarms: none found. Tag branches (:2259-2266, :2636-2641) and `_own_role_proved` (:3182) keep their effect. TX_A (s29942) is tag-proved, and s29942 has no lease fixtures.
4. Cost: holds at most 4 starts, standing at most 10, confirm at most 4, all inside READ_BUDGET_S of 10 s (lease.py:52). A failed or slow read raises Unknown and refuses (guard_merge.py:3157). Real-origin probe: deny in 2.5 s, against 2.3 s with no id. A tagless cloud confirm now pays one ls-remote before its refusal.
5. By code reading, the five red cases refuse on main for their named rule. The trailer shows 6 failed on 34b6da0, and guard_merge.py and guard.py are unchanged from there to main. Fixtures exist (s13406.py:857-1068). The cost pin is real. No assert found that cannot fail. Gaps: F3.
6. The 104b quote matches the brief exactly (session-tiers.md:187). The 96b text differs by file: the plan says "Any hat lease proves the standing role", the picks and session-tiers.md:186 say "any role lease". Both include batch-runner. Lines 186 and 271 say "open for the owner", which is stale under 104b (F1). Pick 2 is wrong: the confirm gate is cs-repo (:2639), and the record says so. Pick 5 is wrong: own_session.py:181 voids with or without a record, and the record says so.
7. Refusal text is unchanged. ROLE_REASON (guard_merge.py:2127) names no `lease take` or `--role`. README.md is outside the picks' file list (F5).

Findings:
- F1 blocking, fix in this PR. [Important] other: guard_merge.py:2233 standing arm reads STANDING_HOLDERS only. 104b approved 96b "exactly as worded": any role lease proves standing, and batch-runner is a role lease. Fix: add LEASE_BATCH to the standing names, correct session-tiers.md:186 and :271, add a red `--role standing` case with lease/batch-runner held. No merge power is added, since confirm still needs cs-repo or the batch lease (:2639-2644).
- F2 nit, note `confirm-clause-no-record`: merge-confirm-repo.md:22 says no record is a refusal. A cloud lease holder with no record now passes.
- F3 nit, note `hat-tests-no-record-tag`: no case for set_session_tags with no record (own_session.py:181). No standing revoke or unreadable-remote case.
- F4 nit, note `hat-lease-glossary-name`: "hat lease" is a new name. The glossary lease row names kinds by hat ("triage lease"). "batch merge" clashes with the glossary's "batch".
- F5 nit, note `readme-outside-scope`: README.md:228-239 is outside the picks' list. s13410 comments cite "Sim Manager pick 2/4", which is history, not why.

Input Needed: the exact 96b option text, from question 96. The plan and picks differ. F1 does not wait on it, since both wordings include batch-runner.

Next: fix F1 with F2-F5 in one lane, then a fix verifier that names F1.

Checks: REST head sha. `git diff --stat` and patch against origin/main...FETCH_HEAD. The four context files, read whole. `git archive` of hooks, merge, tests, lint and bin into the scratchpad (no checkout, no repo write). Four probes on the head copy (cloud with real origin, cloud with no id, malformed id, local with id), all deny. A read-only ls-remote glob check. Red-run base reachability. Not run: test_guard.py, the merge tests, cheap-lints, or the 935 run.
