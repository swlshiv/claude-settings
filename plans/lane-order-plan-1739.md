# Feed order per lane (Explore audit, Opus, 17:39 CST Nov 28)

Read-only audit of claude-settings-open-work.md against main 15ec1065fe. PR states not proven by REST are UNKNOWN; verify each close by REST before removing a sheet line.

Audit result: the queues are stale. About 12 queued items are already merged to main, and most of them merged on Nov 26, before the account move. The guard split lane is nearly empty while the lane worker holds about 100 items. I made no gh call, so open or closed PR state comes from the sheet's 16:41 REST read plus merge commits on main (main is at 15ec1065fe, the PR 3907 merge, 17:20). I matched branches to PRs by their slugs; any PR state I could not prove is UNKNOWN.

**Done**

OTHER: feed order, Roles lane. Live now: PR 3920 (judge words), PR 3987 (rule anchors), PR 3892 (desktop sends count, moved 17:21), PR 3924 (brief quote) and PR 3967 (every-reply judge log). The PR 3924 and PR 3967 branches last moved Nov 25.
1. R-ciw (CI check-in false alarms) | READY after PR 3892 (both edit hooks/stall_watch.py) | Blocks Stops in local sessions in every repo. Main still matches only `words[0] == "merge"` (stall_watch.py:1145). The CronCreate part is already done (:995). Re-port branch checkin-cancel-on-merge (18 commits, 1087 behind). Medium.
2. Lanes hold non-live content, answer (a) | READY after PR 3962 (both edit hooks/reread_check.py, drop check at :448 and :509) | Cuts every resume handoff. Put handoff-item-needs-description in the same brief: it edits the same check the other way. Medium.
3. N3 part (roster local ids) | READY | Three repos hit it; hooks/own_session.py. Feeds N14 and N17. Medium.
4. Owner-started resume has no forced handoff read | READY | Owner 16:46. Reuses the unread-handoff check (test s37949-handoff-unread). Small.
5. N7 (lost-work check skips lease branches) | READY since 10:30 | First gate of N14 and N34. Small.
6. N14 (lease proves roadmap and page writes) | PLAN now | The roadmap-one-writer gap hit three repos. The plan re-judges the N9 and N13 gates: neither names a shared file. Large.
7. R2 (shared-savings record, plus a restatement in planner and builder agent files) | READY | Docs only; take Q48's "decision record". Small.
8. A2.10 (brief templates; folds in G5 and the record-writer checklist) | PLAN (Opus plan running since 17:25) | The "after PR 3354" gate is stale: owner granted the plan 17:22. Large; every brief gains.
9. Session title rule, plus the Local hats gap (a Mac start_session has no tags) | PLAN (pick the character limit) | Edits guard.py lane-title-slug and shared_names.py, after PR 3892. Medium.
10. N10 (record-writer and test-author model refusals) | READY | Its gate N4 merged (PR 3974, model word sticky, 31013e9d17). Read PR 3958 (Done-item model names per window) first. Small.
11. R-bd, with R-bd-role folded in | READY | Builder runs lost. The "after PR 3967" gate has no shared file: PR 3967 edits only hooks/reply_judge.py. Medium.
12. R-ready-subagent (base and widened cases) | READY | Same no-shared-file reason. hooks/guard_merge.py:2500 `_ready_pass_shas`. Small.
13. N33 (feedback inbox `paused:` field) | READY | "Handoff says merged" is false: hooks/feedback_guard.py has no `paused`. Small.
14. N26 (glossary resource-manager entry) | READY | Gate K3 has no shared file, and no .md on main names a resource manager. Small.
15. step-word-needs-a-step-file, moved in from the lane worker | READY after PR 3892 (lint/report_guard.py) | Small.

Roles rest, in order: E3a (after PR 3987), Resume-audit guard, PR 3354 rebuild, Session-start card fix plus start-session-not-pretooluse line 7 (GATED: owner test), N5 (ASK 11.Q1), R-remedy, R-time, builder-test-edit, E7, R-archive, R-page, N18, E6, K26 (moved in), R-rul, R-mem, R-fp, Q47-E2, N1, N8, N31, N19, N35, E5, E8 (PLAN back; its build is PR 1c), N32 (PLAN), R-ownpid (PLAN; the Opus-word gate is gone, 17:22), N27 (PLAN), N34 (PLAN), N9, N13, N15, N16, N17, N21 (ASK Q5), N22, N28, waiting-page skill text, N20, N29, N25, N23, N24, Every-reply judge note (ASK: confirm pick), Platform table (GATED: Windows session), GhLock, Messaging via git, R-brake (ASK 14.Q2), Remote Control (A10.8), N30 last.

OTHER: feed order, lane worker. Live now: xcconfig-not-code, PR 3981 (guard loader cached), PR 3988 (kill test reaps holders), PR 3961, PR 3925, PR 3918, PR 3952, PR 3953, PR 3973, PR 3975, PR 3963, and the hang-stop-first plan. Their branches last moved Nov 25, so each needs a merge of main and a new diff before its slot: PR 3962, PR 3986, PR 3968 and PR 3982. Lane pr-body-rule-lines-known has no branch on origin.
1. install-refuses-temp-clone | READY | Live incident 16:36: a temp-clone merge repointed ~/.claude/settings.json. Small. The "after PR 3981" gate is weak: the script runs install.sh (install_from_main.sh:9), which PR 3981 edits, but the fix sits in a different file.
2. PR 3988 check before it goes | READY after PR 3981 | Owner 17:22. One reviewer read of every exit path, plus Windows and cloud. Small.
3. shared-venv | PLAN, high | Owner "EXTREMELY frustrating"; every repo's worktrees. Large.
4. L12 (batch or solo at merge time) | READY | Gate L10 is met. Main keeps `BUILD_THRESHOLD = 10` (merge/merge.py:3367) is false (see decision session-tiers, item 2: `BUILD_THRESHOLD` is gone, `batch_verdict` replaced it) while session-tiers.md:126 says no count triggers a batch. Folds in C-127, the rest of Q25, and G18 F. Medium.
5. L8 (launchd PATH) plus the Q18 reload check | READY | The daily sweep exits 1; janitor/install_launchd.py has no PATH. Small.
6. Split CI job checks-hooks | PLAN | 19 minutes on a docs-only PR. Takes the checks.yml slot after PR 3986. Medium to large.
7. K27 (brake host config) | READY | Unblocks K30 and Q13. Medium.
8. Worktree reaping, dirty-tree archive-then-remove part | READY | The oldest-first part is on main (janitor/sweep.py:3412). Medium.
9. L5 (test teardown) with L9 | READY | 853 leftover folders. Medium.
10. L7 (DerivedData of gone workspaces) | READY | No Library/Developer path in janitor/. Unblocks K21, K33 and K25. Medium.
11. C-lag (child-repo lag check) | READY | Approved 18:39 Nov 25; nothing on main. Medium.
12. G2 lane A record half | READY | merge-needs-current-base.md:11 reads "fully run" as "`checks` job passed"; the item asks for "ran every job". Reconcile the two. Small.
13. Windows first-session git pin | READY | Small.
14. B21.3 and B21.4 | READY | Small.
15. Merge.py drafts and Open draft PRs on no list | READY | One Explore pass, then keep, re-port or close each. Small.

Lane worker rest, in order: Q26 (c), B3.4b, PR 3930 plan, sim-runtime-newest-passing, Q20, Child exemptions, Compile lease lane, F8, B7.1, L6, L11, G13 C and F, G15 B, PR 3942 (rebuild or drop), Feed 00:42 item 2 (rides hang-stop-first), item 3 (PLAN), C3 check, Closes batch, K14, K1, K18, K16, K17, K31, K30 (measuring), K3, K4, K36, K37, K39, K40, K41 check, K2, K5, K7, G14, K8 to K12, K44, K19, K21, K33, K35, K25, K32, Q23, K13, B15.6 (ASK item 894), B15.7 (ASK group 15 Q1), B9.3, B11.4, K48 (PLAN), G16 I, G20 lane A, G20 lane B, G21 (ASK per repo), G4, C-ci, C-reno, L13 (ASK M1-M3), K38, K42, K43, K45, B21.2 check, Triage acts, B18.2 check, Route B lanes (ASK). Parked: G10 B.

OTHER: feed order, guard split. Live now: PR 4016 (checkout family move, branch guard-move-checkout-2, moved 16:42).
1. zsh-colon-modifier-guard | READY | A new rule, so no move clash. Small.
2. Handoff family move (hooks/guard_handoff.py is an 8-line scaffold) | READY after PR 3962 | Lets the Roles handoff items build in the module.
3. model_cap family move | READY | Before N10, E5 and E8.
4. scratchpad_owner family move, then the "scratchpad-owner refuses own result file" gripe (moved in).
5. K28 (moved in) | After PR 4016, not after K27 | The rule lands in guard_checkout.py; K27 shares no file with it.
6. G10 D (moved in) | READY | PUSH_REASON is now at hooks/guard_push_delete.py:1693 with no decision cite. Its K2 gate is only a notes.md line.
7. drops-lines-trailer-at-push (moved in).
8. Both T4 shared-tree gripes (quoted words; the `-C` path) (moved in) | hooks/guard_shared_tree.py.
9. K29 (moved in) | After the PR 3339 decision.
10. Simulator, pages and paths family moves.
11. The two rule merges | Reconcile with D1's four guard merges first.
12. Lane-by-slug fix in guard_cite.py.
13. K23, then K46, then K47 (moved in).
14. GS-report re-port, plus Stale idle drafts nobody revives | One decision per draft.
15. Phase 2 RULES table, last.

OTHER: placing the "Defined, not yet placed" items.
- PR 3988 check → lane worker #2.
- shared-venv → lane worker #3.
- Merge.py drafts and Open draft PRs on no list → lane worker #15.
- Stale idle drafts → guard split #14.
- Feedback inbox as session context, and handoff-labels-and-backup → Roles PLAN, after Lanes hold non-live content. The backup part asks whether to make a private repo (see questions below).
- fb-0023-6 (question letters keep their text) → Roles, with E6.
- Restart plan staleness → a Sim Manager audit, then a Roles rewrite after R2. The plan was last touched Nov 25 (e5f54c1d27), not Nov 11.
- These stay unplaced, each waiting on its named plan: Load audit plan, K49, Spend log, Refresh of skills, mods and themes, fb-1606-1, fb-1859-1, fb-0116-1 and fb-1608-6 (Sim Manager's work), and fb-1529-1 (ask not read).

OTHER: cross-lane collision schedule. Branches that moved today go first.
- hooks/guard.py and hooks/mutate_guard.py: PR 4016 → PR 3981 → PR 3962 (merge main first) → handoff move → Roles handoff items → model_cap move → N10, E5, E8 → PR 3924 (after the PR 3659 decision) → K27 → R-bd, N14, session title → the other moves, each before the items that touch that family → phase 2 last. PR 3981's current diff does not include mutate_guard.py.
- merge/merge.py: lane worker only. PR 3961 (branch cancelled-run-reruns-failed-only) → L12 → K18 → K31 → G20 lane B, then Roles N16 and N17.
- hooks/question_form.py: PR 3920 → N18 → E6 → K26. Remove PR 3967 from this order: neither of its candidate branches touches the file.
- .github/workflows/checks.yml: PR 3987 (nearest done) → PR 3968 and PR 3982 (branches tool-pins-wiring and macos-jobs-skip-on-skipped-daily) → PR 3986 → checks-hooks split → Q32.
- lint/report_guard.py: PR 3892 → step-word → N19 → E7 → the T4 report-shape gripe. All in Roles.
- hooks/shared_names.py: the PR 4021 clash is gone (merged 17:08, f213197c3c). Order: PR 3892 → N10 → session title.
- hooks/stall_watch.py: PR 3892 also edits it, which the sheet misses. Order: PR 3892 → R-ciw → the T4 draft-or-ready toggle gripe.
- hooks/reread_check.py: PR 3962 → Lanes hold non-live content plus handoff-item-needs-description.
- hooks/precompact_handoff.py: no open branch touches it. The sheet says B7.3, B7.4 and edits to it ride with PR 3962, but that branch's diff has none of them, so they are unbuilt. Roles only.

OTHER: items to close without building.
- N4 (sticky model word): PR 3974 merged.
- R0 (kill rule reads nested shells): PR 4000, 04b0a17d25; guard_kill.py:97 `nested_kill_texts`.
- R0c (handoff rules read shell writes): PR 4001, 7639443c62; guard.py:1746 `handoff_shell_writes`.
- R-rrt (red-run trailer judges old commits): PR 4010, 6907d4c81c, "judge only test commits the pushed remote does not hold".
- R-loadgen (load generators need a time limit): PR 4011, ddd0813abe; guard_kill.py:720 `LOAD_GENERATOR_WORDS`.
- L10 (one lsof scan per run): PR 3999, 92d25e4d7d; sweep.py:2174 `_open_files_under`.
- K34 (agent-end oldest first): PR 3992, b6371919c8; sweep.py:3412.
- Feed 00:42 item 1 (member-green gate): PR 4003, e3b47970fc; merge.py:3406.
- PR 3944 rebuild (merge tool reads main after a 405): superseded by 03b0139f3c; merge.py:2260 `main_merge_of`.
- T5 "no guard refuses a read-only agent's write": guard_readonly.py, rule readonly-shell-write.
- Q27.4, option (a) only: PR 3994, bf7665839b (session start prints the main-ref check). Option (b) still waits on the owner.
- PR 3907 and PR 4021 in "In the works": both merged, at 17:20 and 17:08.
- G6 A1 (brake cleanup pass): drop. docs/decisions/machine-load-brake.md:19 already covers it.
- Already marked answered or moot on the sheet: P2, the "(the next report)" wording, the PR 3981 beat cost, and the Opus go for held plans.
- Branch model-grant-scope-by-judge: 0 commits ahead of main, so PR 1c has nothing built. The standing grant allows deleting it.
- The guard-move-checkout branch is superseded by guard-move-checkout-2.

These are re-points or folds, not closes:
- N29: re-point to 90/93/97 (decision usage-brake, PR 4017).
- K12: its 94% gate becomes 90%.
- Q25 rest and C-127: fold into L12.
- R0b: its page-writer-none part is done (PR 3997); the rest rides PR 3892.
- B21.2: check. test_cheap_lints.py:6 already exits 2, but that pin is from Nov 22, before the Q27.1 answer, and a verdict-keeps-no-checks-line branch exists.

OTHER: lane balance. The lane worker is overloaded with about 100 items in three separate file clusters: merge.py, checks.yml and sweep.py. Guard split holds 3 lines. The nine guard-family items moved above balance them. A family move must stay a pure move that the move-proof script (PR 3995) can prove, so each fix is its own PR after that family's move. A fourth lane is warranted: a machine lane for janitor, load, venv and leases (L5 to L9, worktree reaping, K20 to K35, B3.4b, PR 3988, K27, K30, Compile lease, shared-venv, L13, with N27 from Roles). It shares no collision file with the merge.py or checks.yml work.

**Deviations**
- The sheet says nine family moves. Main has seven 8-line scaffolds, six after PR 4016. A family with no scaffold would not show in that count, so this is unreconciled, not a correction.
- Session-start card: no matcher changed after the catch-all `mcp__(?!ccd_session__start_session$).*` (settings.json:269, c18132c88a, merged as PR 3977 on Nov 26). The account move came in between, so the owner test should tell the two causes apart.
- I did not read the lane handoffs or PR bodies. The state of PR 3659 and PR 3339 is UNKNOWN.

**Input Needed** (most valuable first)
1. Session-start card: run the Bypass test with the catch-all removed, on the new account?
2. Start a fourth lane, a machine lane, as above? Recommend yes.
3. F29 holds: PR 3991 lets merge `--ready` and `--confirm` past the foreground rule. Keep it, narrow it, or revert it?
4. Q5: an agent past worktree removal gets a fresh agent with the old report? This decides N21 and every lane's reruns.
5. Q32 with the checks-hooks split: run lane-touched-tests at ready only (483 of 2,983 runner minutes)?
6. 14.Q2 and page item 540: where does the usage brake live, and which accounts does it apply to? This gates R-brake, N29 and Spend log.
7. 11.Q1: go with N5, the SendMessage rule rewrite? Its judge refuses valid gripe sends today.
8. Q27.5 and Q17: how do child repos get updates? This gates C-lag, G21 and Q20. Also tell me whether handoffs may go into a new private repo.

**Next**
- Sim Manager: mark the closes, re-points and moves above, then feed Roles R-ciw, lane worker install-refuses-temp-clone, and guard split zsh-colon-modifier-guard.
- Unstarted: none (read-only audit).
