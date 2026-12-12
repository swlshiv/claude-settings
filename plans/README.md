# Consultant queue: group plans, corrected by the refuters

Sources: `group-N-plan.md` and `group-N-refuter.md` (N = 2 to 21). Where they disagree, this file follows the refuter and marks it "(refuter)". Code reads were at claude-settings origin/main 6ada05f809. Each lane that changes a check's verdict needs a test-author (red first), a builder, and one fresh reviewer.

Status lines (added 17:08 CST Nov 25 from the 16:54 Opus review of the queue division) follow each Verdict. A status is stands, dropped, merged into, split into, dissolved into or reshaped, with the reason. A dropped or dissolved group keeps its text below; each item keeps the home its Status names. Ids: B-n.m is a line in Part B of claude-settings-crosscheck.md; K, N, E and F ids are open-work or crosscheck items; Q ids are owner questions.

## 2. Merge tool proofs
Verdict: HOLDS WITH CHANGES
Status: DROPPED as a group (16:54 review). `proof-live-head-green` is K15 (proof is the live head's green run), built as PR 3951; it waits only on PR 3872. `draft-confirm-merged-tree` stands alone as K31. B2.3 (note F4) is in K2 (notes become files); B2.4 is on open-work's "Closes, any time idle" line. The owner question below goes with K31.
Start now:
- `proof-live-head-green`: in `confirm`, when the proven head is not the live head, read the live head first (the read at merge/merge.py:5955 already exists). Green live head is the proof; red or unknown refuses; pending judges the proven head as today. Place it before the lane-lint lift (:5942-5947). Preview path (:5241) gets the same lines (refuter). Files: merge/merge.py, merge/test_merge.py, docs/decisions/merge-needs-current-base.md (:15 and the :35 cost line, which says "one read").
  - Add a "Departs from:" line for merge-needs-current-base.md:15 (refuter). Controls already exist: test_merge.py:11253, :11265, :11194, :11211. Add no new red-live-head control (refuter).
- `draft-confirm-merged-tree`: a draft's `--confirm` runs the ready checks in an `open_merge_worktree` tree when the head lacks the tip but merges cleanly (merge/merge.py:5689, :5695). Lower priority: the harm is one wasted ready run, not a bad merge (refuter). Files: merge/merge.py, merge/test_merge.py; delete debt docs/debts/draft-confirm-merged-tree.md at merge.
Waits: none.
Close or drop:
- Item C (PR merged after the tool refused it): shipped in PR 3803; part 2 stale after the owner's 14:04 CST redirect. File F4 (no report-guard test names `set_auto_merge`) as a note.
- Item D (batch proof mode): settled by ruling r42; batch route is `merge/combine_train.py --build`. Re-point the "OWNER'S CALL" line at facts :272.
Owner questions (non-blocking):
- Should a draft `--confirm` take `--ready`'s path (`merge_main=True`)? (a) Keep two paths. Recommended. (b) Collapse; pushes a merge commit where today nothing is pushed.

## 3. Worktree safety (T1)
Verdict: HOLDS WITH CHANGES
Status: MERGED INTO the sweep.py series (16:54 review), with group 8, B6.2 `derived-data-sweep` and N27 (cleanup of cloud sessions and in-session agent worktrees). `brief-standing-lines` (B3.1) is done (PRs 3879 and 3909, on main). `worktree-remove-rename-first` (B3.2, K25) and `sweep-busy-by-command-path` (B3.3, K33) join the series. B3.4 part (b) waits on Q2 below: the owner leaned (a) at 10:30 CST Nov 25 ("likely this"); Sim Manager pick (a) is on open-work's Q16 line. B3.5 and B3.6 stay as closes (B3.6's note is in K2).
Start now:
- `brief-standing-lines`: drop "git reset" from hooks/agent_brief.py:24 for writer types only; read-only types may run in the caller's checkout, where no guard stops `reset --soft` (refuter). Also decision `agents-get-standing-rules` line 7; re-point hooks/test_agent_brief.py:78, :311-312, :378. Add one writer-only "commit test evidence" line to `COMMON`.
- `worktree-remove-rename-first`: `remove_worktree` moves the tree to `sweep.trash_name(path)` then runs the detached delete with no time limit (janitor/sweep.py:2792). One home for the detached delete: janitor/agent_end_reap.py:336-384 calls it. Files: janitor/sweep.py, janitor/agent_end_reap.py, merge/merge.py (third caller, `cut_local` after `remove_held_tree` :2643-2662; refuter), decision `when-a-worktree-may-be-removed` line 25. Close debt `sweep-no-deadline-many-trees`.
  - Added by the refuter: unregister the moved tree before the branch cut (sweep.py:3339-3375), or say branches wait one pass. Give "a later pass finishes trash-named trees" a home: `find_trash` (sweep.py:3083-3096) scans only inside registered trees.
  - Re-anchor the mutant on the relock lines, now sweep.py:2802-2803 (refuter).
- `sweep-busy-by-command-path`, part (a): `processes_in` also keeps a tree when a process command line names it by full path (janitor/sweep.py:2330-2449). Cost of one extra `ps` per tree is unmeasured (macOS reads cwd, not `ps`).
Waits:
- Part (b) (own-lock removal of a running agent) waits on owner question Q2 below.
Close or drop:
- PR 3800 (open draft, head f00f781256): close; ruling option c rejected it. Its branches are archived. Live state unknown to the refuter.
- The gripe's guard on every worktree removal: drop; every incident came from the sweep or the app.
- The app's own auto-clean: not fixable here; committed evidence covers it.
- Banchi named-file refusal: a note file, not a lane.
Owner questions (non-blocking):
- Q1. Brief line: (a) drop reset only; (b) also drop `git checkout <path>` and `git restore`, keep "Never run git stash". Recommended (b). Lane builds (a) meanwhile.
- Q2. Part (b): (a) need the agent's stop row via `agent_finished`, transcript check included (not `stopped_agents`); (b) set `own_lock_rule` False by default (sweep.py:890, :3221). Recommended (b) (refuter): deletes code, needs no import (sweep cannot import agent_end_reap), and closes debts `own-lock-frees-quiet-running-agent` (notes.md:614) as well.

## 4. CI truth
Verdict: HOLDS WITH CHANGES
Status: DROPPED as a group (16:54 review; closes only). B4.1, B4.3 and B4.4 are on open-work's "Closes, any time idle" line. B4.2 (one note for the brief side) is in K2.
Start now: none. The refuter measured q_max by REST: an all-skipped draft run reads `skipped` and is already dropped (hooks/ci_wake.py:420, :436). Lane `ci-wake-all-skipped` is dropped (refuter).
Waits: none.
Close or drop:
- Item A (all-skipped draft read as green): fixed by fe92fc7e8c, 0d0dba6eeb, 5f15d11b63. Re-point gripe 17's SORTED tag to docs/decisions/ci-wait-reads-run-status.md:20.
- Item B (red on main travels unproven): cheap-lints half built (084facee68, 01b9b983ba). The consultant takes option (a): close B and file one note under docs/notes/ for the brief side; name it under Done (refuter; `parallelism-keep-going`).
- Item C (stacked merge): closed by owner ruling (owner-decisions:99-100).
Owner questions: none (refuter drops the plan's Q1).

## 5. Local checks before a ready run
Verdict: HOLDS WITH CHANGES
Status: STANDS (16:54 review). Items are K16 `rule-audit-in-ready-checks` and K17 `claim-red-run-trailer`; open-work holds their order.
Start now:
- `claim-red-run-trailer`: add one constant beside VERIFIED_CLAIM (merge/merge.py:2312); `commit_claim` (:2427) writes `Red-run: none: ...` in the same trailer paragraph. Test goes in class `VerifiedLine` (merge/test_merge.py:29780; refuter). Add a line to docs/decisions/red-run-trailer-on-test-commits.md rule 3. Reviewer required.
- `rule-audit-in-ready-checks`: add "Rule audit fixture suite" to readyChecks in .github/stamp.json:10 (about 19 s per ready run). Added by the refuter: edit the cost docstring of `pre_ready_rows` in merge/merge.py; add a checked-in case in `PreReadyDeclared` (merge/test_lane_lint.py:5208); add a Mistake/Harm/Cost paragraph to docs/decisions/lanes-run-no-full-ci-job.md (:61 pattern; mistake is PR 3858). Reviewer required (no skip hedge).
Waits:
- PR 3871 then PR 3872 keep their order. Lane B and PR 3871 both edit .github/stamp.json; expect a conflict, so the second merger merges main first (refuter).
- Claim-lane and rule-audit lane both touch merge/merge.py in different regions; they can run in parallel.
Close or drop:
- Ruff-only-in-CI case: done by e0f303130e.
- gripes:233 (draft confirm on the head alone): belongs to group 2.
- PR 3551: serves gripe 104, not this group.
- Name each as moved or dropped (refuter): gripe W (macOS-only job before merge), the MCP pin case (gripes:117), branch `ci-python-pin-315`, gripe 230's "ready pass that runs nothing refuses" (ruled out at lanes-run-no-full-ci-job.md:57).
Owner questions (non-blocking):
- Q1. May the consultant send Banchi triage two items (map-fix in its stamp `regenerate`; declare `merge.readyChecks`), and the readyChecks note to home, degen, mailaudit? (a) Relay. Recommended; also one line in skills/plain-english-map/SKILL.md (assign it to a lane, refuter). (b) Claim step runs map-fix itself (second home). (c) Leave it.

## 6. Load, disk and compile brake
Verdict: HOLDS WITH CHANGES
Status: SPLIT INTO 6a and 6b, and B6.2 leaves (16:54 review).
- 6a brake values: B6.1 `brake-host-config` (K27), B6.3 `lane-lint-load` (K30), B6.4 (measure builds; the owner grants the values: open-work Q13).
- 6b compile lease: B6.5 `compile-queue`, A6.5 and A6.6 (one Consultant lane; lease-home has merged).
- B6.2 `derived-data-sweep` (K20) moves to the sweep.py series (group 8).
- The review places no home for B6.6 (PR 3789 merge order), B6.7 (closes) or B6.8 (richer sim-lease status, no lane). They stay here.
Start now:
- `brake-host-config` (A2): read memory 85/95 and the disk values (hooks/guard.py:5398-5401) from per-host config; today's values stay defaults. Widen to sim-lease's own load limits (refuter). Consultant picks the config file and says where.
- `derived-data-sweep` (C): add `derived_data_pass(confirm)` beside `leftover_temp_pass` (janitor/sweep.py:2214), Darwin only, keeps unreadable, live, unmounted or under-1-hour folders. Files: janitor/sweep.py, janitor/test_sweep.py, janitor/GUIDE.md, build-dirs-reaped-at-agent-end.md. Add or drop with a reason the cause-side fix: `bin/sim-test` passes `-derivedDataPath <worktree>/DerivedData` (refuter). Copy a real `info.plist` as the fixture.
- `lane-lint-load` (rebuild PR 3771): port the 166 test lines it already has in merge/test_lane_lint.py (refuter; the plan said it had none). Reuse `mutate_load_per_cpu` (merge/merge.py:3765). Read the 4.0 limit from A2's config, so order after A2 (refuter).
Waits:
- A3 (measure DegenKit builds 1-4 at once): after A2 is on main and no lane builds; owner grants the values.
- A4 `compile-queue`: after group 1's lease tool (group 1 lanes 3-4 build `lease/triage` in the one git lease family; refuter).
- PR 3789 also edits tests/guard/s39497-load-brake.py; name a merge order against any lane that edits it.
Close or drop:
- A1 (agent runs cleanup at a full disk): not built (refuter). Orchestrator is unbraked and runs the sweep; the recovery gap goes to the other-checkout guard (group 10). If ever built, count `load-brake` refusals against catches first (10:42 CST ruling).
- B (mutant scratch copies): fixed (98a5afaae5); re-point gripes:90 and owner-decisions:112. PR 3774 already closed.
- Move PR 3789 to group 5. Drop the fall-rate term and "write limit" from the gripe title.
- Dropped silently by the plan, now open: queue :42 "bin/sim-lease richer status (resource-manager 1c)". Name it as a lane or drop it. Unknown whether "1c" is role-ideas.md:176.
Owner questions (non-blocking):
- When git cannot be read, should a compile take (a) grant, as the brake does on a read error; or (b) refuse? Recommended (a), compile kind only. Departs from the triage lock (role plan :44).

## 7. Stop-guard noise
Verdict: HOLDS WITH CHANGES
Status: SPLIT (16:54 review).
- B7.2 `repo-send-names-triage` goes to N33 (the `paused:` field on a feedback-inbox repo item; owner "approved" 11:08 CST Nov 25).
- B7.3 `nudge-keys-on-handoff-age` goes to the handoff lane (Consultant; precompact_handoff.py edits).
- B7.1 `inbox-skips-checkins` and B7.4 `report-reason-own-rule` stay here, unblocked by the count source (owner "sure" 12:22 CST Nov 25: count misfires from transcripts). The B7.5 and B7.6 waits clear, except Q4 for B7.4 part (a).
- B7.7 is on open-work's Closes line.
Start now:
- `inbox-skips-checkins` (A): skip named non-owner `source` values in `capture` (hooks/local_time.py:238-252). One new skip-list constant in hooks/shared_names.py; do not move `OPUS_ASK_SOURCES` (allow-list, fails closed; refuter). Keep `sdk` saved. First act: dump a real CronCreate fire; if `source` is absent, test the `FIRED_TASK` block (override.py:151) and `promptSource`/`origin.kind` markers (override.py:492-512).
- `repo-send-names-triage` (B), text half: the block reason names `cs-build:triage` + `cs-repo:<repo>` (hooks/feedback_guard.py:1719-1722).
- `nudge-keys-on-handoff-age` (C): `_checkpoint_facts` also needs `NUDGE_STEP // 2` tokens since the last handoff write or compact_boundary (hooks/precompact_handoff.py:1035-1048). Rewrite precompact-handoff.md:83 and also :81 (refuter).
- `report-reason-own-rule` (D), part (b): anchor the turn on `owner_text` so a `queued_command` does not inherit the earlier landing (lint/report_guard.py:3693-3696). First act: read the banchi 2026-11-23 10:05 refusal in its own transcript (only source).
Waits:
- B paused-send form waits on Q1. D part (a) waits on Q4.
- A, C and D(b) loosen a guard; each needs a refusal-versus-catch count and ~/.claude/guard.log has 0 such lines (refuter). Wait on Q5, or change refusal text only.
Close or drop:
- No-compaction alarm (PR 3824) and partial-read clear (PR 3840): fixed. PR 3691 closed unmerged (artifact read-backs landed in PR 3752).
- Note `report-on-empty-turn-unchecked` (notes.md:514): for the cull.
Owner questions (non-blocking):
- Q1. Paused repo send: (a) `paused: <ruling and time>` on a `[repo]` item. Recommended. (b) Keep the re-kind-as-note workaround. [ANSWERED, owner 11:08 CST Nov 25: Q14 E1 "approved", so (a). Built as N33.]
- Q2. Burst of short go-aheads: (a) keep the burst rule; (b) one item may cover a run. Recommended (b).
- Q3. Skip `NOTICE_FRAMES` in `capture` too: (a) yes once A shows `source` covers them. Recommended; closes debt `inbox-saves-other-notices`. (b) one tag at a time.
- Q4 (refuter). The " (rule reports-order-of-labels)" suffix is required by guard-remedy-not-to-owner.md:216. (a) Keep it; reword only, meaning kept (10:42 CST). (b) Owner rules a change. Recommended (a).
- Q5 (refuter). Count source for the 10:42 loosening gate: (a) transcripts. Recommended. (b) Owner waives the count for these three. [ANSWERED, owner 12:22 CST Nov 25: Q14 K1 "sure" (count from transcripts), so (a).]

## 8. Janitor cleanup
Verdict: HOLDS WITH CHANGES
Status: MERGED; this group is the base of the sweep.py series (16:54 review). Joined by group 3's B3.2 and B3.3, B6.2 `derived-data-sweep`, and N27 (worktree cleanup for cloud sessions and agent worktrees inside one session; reopened by the owner 10:30 CST Nov 25; needs a plan). Open-work items: K20 (B6.2), K21 (B8.2, B8.6), K25 (B3.2), K33 (B3.3), K34 (B8.3), K35 (B8.4); open-work holds their order. B8.5 is in K2.
Start now:
- `sweep-gone-cwd-live` (A, first): in `_under_by_identity`, an ancestor whose lstat is FileNotFoundError or NotADirectoryError is not a match and not unresolved (hooks/git_reads.py:791-800). `_path_identity` (:774-778) must report the error kind. Point CutBranchTree at a temp config folder (merge/test_merge.py:64, :545-548). Mutants at hooks/mutate_guard.py:1622 must stay red.
- `sweep-dirty-copies-label` (B): split "dirty" into "copies only" and "N files on no remote". Simpler (refuter): hash the dirty files once, then one `git cat-file --batch-check`; word it "copies held in this repo". Files: hooks/git_reads.py, janitor/sweep.py, one line in the decision record, janitor/test_sweep.py.
Waits:
- `agent-end-oldest-first` (C): after A merges, measure the pile-up first (refuter). Bound the oldest-idle sort by the stage deadline or read admin timestamps without git (sweep.py:688-701); cap the stop-row trim like `MAX_RUN_LOG_ROOTS` (sweep.py:2595-2611).
- `sweep-fast-lists-strays` (D): after B (both edit `print_sweep_report`). Also fix the false zero for husk and trash scans, or print "not scanned" (refuter).
Close or drop:
- Launchd-copy cause: not "closed" (refuter). It matches today only by chance; keep as a note or risk.
- "Caches only" and `.build` reap: move to group 6. Lane-end archive-and-remove: group 1 lane 6. Orphan rule half: settled by "Commit it". "Skip the idle wait": already on main.
- PR 3572 (open draft, same region as B): rebase or close.
Owner questions:
- Q1 (conditional, refuter). May the sweep delete a stray folder? First check banchi `huskNames` against the 11:05 folder; the husk rule (sweep.py:2931-2953) may already answer. Only if not: (a) list only; (b) remove a stray holding only ignored files. Recommended (b).
- Q2. Rewrite the installed nightly plist by re-running janitor/install_launchd.py from main (changes a launchd job on the owner's Mac)? Recommended yes. No lane waits.

## 9. Page leftovers
Verdict: HOLDS WITH CHANGES
Status: STANDS (16:54 review). Items are K11 `merge-newer-wins` and K45 `page-wake-retry` (after N8). B9.3 (order against draft PR 3270) is still unknown. B9.4's trigger is met: PR 3863 merged 11:13 CST Nov 25 (e4118d2ae4). 9.Q1 and 9.Q2 are still open, owner.
Start now:
- `merge-newer-wins`: record commit first (docs/decisions/waiting-data-in-repo.md :23 and :40), then export_page.py. Fields win on their own clocks: answer by `at`, reply by `replied`, close by `closed`. Writes are `update` entries, so `write_batches` (export_page.py:949) must change; today batches hold `set` only (refuter).
  - Add (refuter): a red test for the exit-2 stop at export_page.py:1055-1056 (a copy of only newer live docs writes and exits 0); re-point live-wins text at export_page.py:116, :1048 and test_export_page.py:43-44, :75, :2346; a copy answer with `at` beats a live item with no answer.
  - Rank (refuter): one `reranked` time on `meta/page`, folded into this lane. No page.html:1073 field, no item-field-rendered decision change. Whether a guard judges `meta` writes is unknown.
- `page-wake-retry`: click-bound "Tell again" control (skills/waiting-page/page.html:2510-2597, tests/page.test.mjs). Designer before, design reviewer after.
Waits:
- Order against group 1 lane 5 (PR 3270 revival) is unknown, not disjoint: it also carries a wake per owner answer near page.html:2595-2597 and shared item numbers (refuter).
Close or drop:
- Stamp reminder: PR 3863 merged 11:13 CST Nov 25 (e4118d2ae4), so close the gripe now, citing its private-repos-no-ci.md line; file no new note (refuter).
- "Nothing runs `--unread`": stale (SKILL.md:373).
Owner questions (non-blocking):
- Does "replace the live answer" mean the answer group only (by `at`), with `replied` judged apart? Recommended yes. Alternative: replace the whole item, which overwrites live `context`. [Still open, owner. The 14:12 CST Nov 23 ruling (a copy's later `lastAnswer.at` or `replied` replaces the live answer) is the text this question reads; it does not say whether `replied` is judged apart.]
- Retry form: click-bound control (recommended; ruling covers it) or automatic retry (unmeasured, may be refused). [Still open, owner, on the form. The 14:20 CST Nov 23 ruling says retry the wake from the page; it does not pick click or automatic.]
Risk added (refuter): if the live account exports before the merge, the shared copy's newer docs are overwritten first.

## 10. Guard and remedy wording
Verdict: HOLDS WITH CHANGES
Status: STANDS (16:54 review). K28 holds A `other-checkout-read-cd` and C `refuse-says-nothing-ran` (after K27). B10.3 (note) is in K2; the B10.5 closes are K1.
Start now:
- `other-checkout-read-cd` (A): agent calls only (`has_agent`, hooks/guard.py:7333); an agent's cwd resets each shell call. Main sessions keep today's refusal. Positive read list beside SHELL_WRITE_HINT (guard.py:7115), reusing `_READ_VERBS` (guard_merge.py:978). Red tests (tests/guard/s32594-worktree-home.py): allow an agent's `cd X && cat f && git status`; refuse make, mkdir, git fetch; main session bare `cd X` and `cd X && cat f` stay refused (D179); `git log --output` refused. Keep the bare-cd mutant (mutate_guard.py:1812) catching.
- `refuse-says-nothing-ran` (C): one sentence "Nothing in this call ran." in `refuse()` (hooks/guard_core.py:2343), on a deny only, before the override line; check the 800-character reason cap (tests/guard/s27664-owner-judge.py:383).
- `stale-force-push-note` (D): delete note notes.md:1271 only; no PUSH_REASON edit (refuter).
Waits: C shares `refuse()` lines with the "override on refusals that block nothing" gripe; the second lane rebases.
Close or drop:
- B (hand-made tree exemption): closed as already covered (EnterWorktree `path` plus exemption 2, guard.py:7282-7298); file a note (refuter).
- Draft PR 3580: close after archiving branch `lease-remedy-form-d` (live state unknown).
- Conflict-markers half: fixed. `-q` half: to the 11-25 cull. DerivedData item: groups 8 and 6.
Owner questions: none (refuter drops Q1 and Q2).

## 11. Low tier
Verdict: HOLDS WITH CHANGES
Status: DISSOLVED INTO other homes (16:54 review).
- A `mid-task-talk-rule` is N5 (role lane; first revive or close draft 3328).
- B `starter-revive` is K38.
- C `fold-state-smoke` and D `duo-runtime` are superseded by Q19 (owner 14:46 CST Nov 25: "dynamic in the same way everything else is dynamic like node, python, ci, etc"). A simulator's iOS runtime is the newest installed that passes, so the fixed 27.2 steps go. A Consultant builder rewrites the pins in skills/ios-apps/SKILL.md, bin/sim-test and bin/sim-noise-services; Sim Manager does the device acts.
- 11.Q1 and 11.Q2 go with N5 and are still open, owner. 11.Q3 is superseded by Q19.
- The B11.5 closes are in K2.
Start now:
- `mid-task-talk-rule` (A): rewrite the `parallelism-no-mid-task-talk` rule at CLAUDE.md:43-44 in place, citing the 13:19 CST ruling. Then hooks/sendmessage_state.py (:5, `RULE_CITE` :68, wording prompt :69-76, `build_prompt` :153-162) and hooks/test_sendmessage_state.py. Re-point summaries: docs/records.md:37, haiku-prompt-hooks.md:14, questions-go-to-owner.md:27, session-messages.md:102, plus skills/project-ops/SKILL.md:100, skills/design-explore/SKILL.md:66, lint/rule_mechanisms.json:135 (refuter). Red test adds the gripe's own cases (a reply, an owner question to the page writer, a named receiver; refuter). The PR carries a live replay of 10+ refusals and the guard.log count. Brief one line: the Sonnet wording judge could be cut back.
- `starter-revive` (B): reopen PR 3092 (branch `ios-apps-test-shapes-starter-2`, 14cfeb6001), push a plain merge of main; re-point skills/ios-apps/SKILL.md:38 and templates/Makefile.tmpl:4-5. It adds a Swift helper, so it merges on its finished review, not "docs only" (refuter).
- `duo-runtime` (D): SUPERSEDED by Q19 (see Status). Device act on this Mac. Lease both Duo slots, download iOS 27.2, `simctl upgrade` 3553660D and 801F55F4, run `sim-test --device duo`. Re-point SKILL.md:74 and :79; re-check bin/sim-noise-services. Also test `bin/duo-fold` folded and open on 27.2 (refuter).
Waits:
- `fold-state-smoke` (C): SUPERSEDED by Q19 (see Status). It waited on D only, not group 6 (refuter; group 6 edits guard.py, sim-lease, sweep.py). Pick one route on purpose: (i) `sim-test --hold` with a Makefile.tmpl change (bin/sim-test:291-296), or (ii) a fold step inside bin/sim-test. Both states under one boot; settle the reuse path and `--device pro`. Test home: lint/test_sim_test.sh.
Close or drop:
- Stale pin: settled by `dependabot-security-only`. One-build rule: group 6. Source-scan clause: drop (test-practices P1). Render-test starter: one note under docs/notes/. PR 2928: unrelated.
Owner questions (non-blocking; lane A starts on the recommendations):
- Q1. Which receivers pass? (a) "a standing session" (GLOSSARY:68). Recommended. (b) Coordinator and triage now. Departs from the 13:19 list. [Still open, owner. Basis is the 13:19 CST Nov 23 ruling (coordinator, triage or Sim Manager pass); no answer to this widening found. Goes with N5.]
- Q2. "Change its task": (a) refuse only new unrelated work for a running peer; corrections and stops pass. Recommended. (b) Literal reading. [Still open, owner. The 13:19 CST Nov 23 ruling says "change its task" and does not pick (a) or (b). Goes with N5.]
- Q3. Does the iPhone 18 Pro (iOS 27.0) also move to 27.2? (a) Yes. Recommended. (b) No. Departs from the 14:04 scope. [Superseded by Q19: owner 14:28 CST Nov 25 "approved", then at 14:46 CST ruled the runtime dynamic.]

## 12. How repos implement notes, debts and feedback
Verdict: HOLDS WITH CHANGES
Status: MERGED with group 21 into one child-repo series (16:54 review). Reasons: Q20 (owner 15:14 CST Nov 25: no claude-settings cleanup lanes in children; children learn the debt form at their session start); the owner's 15:27 CST ruling that a child's exemption names its rule and reason; one child registry (F20 roster file, F22 `docs/children.txt`; Consultant). Items here: K32 `notes-check-every-repo` (I1) and K37 `debts-readme-todo-home` (I2).
Start now:
- `notes-check-every-repo` (I1): run `lint/check_record_slugs.py` in the PR worktree from the merge tool, next to `undo_check` (merge/merge.py:5217, :5923, :6043), not `debt_check` (it skips when CI is green). Add no root or base parameter; pass `merge_base` the PR's base (check_record_slugs.py:199) and run with `CI=1` so UNKNOWN is red (refuter). Frozen-file and note-shape checks only; no Seen check yet (refuter). Tests drive the preview and merge step, not `--fast-checks`, which exits `unknown pre-ready` in four child repos (merge.py:5620-5623). Files: lint/check_record_slugs.py, merge/merge.py, merge/test_merge.py, lint/test_check_record_slugs.py, actions/stamp/README.md:375-379, docs/decisions/notes-merge-union.md:13. Reviewer required.
- `debts-readme-todo-home` (I2): rewrite docs/debts/README.md:3 in place. Also fix GLOSSARY.md:42 ("feedback log") as a stale line, in claude-settings/GLOSSARY.md (refuter; owner already ruled in session-tiers.md:15).
Waits:
- I3 (child debts born with no Retire line): fold into I1's wiring as a check beside `debt_seen_failures` (check_record_slugs.py:497); waits on Q2 (mailaudit's debt shape). Step `debt-retire-red-on-birth` (PR 2883 closed unmerged; status unknown) keeps the birth-red proof.
- The Seen rule waits on Q3 and group 15's decision.
Close or drop:
- Steps `notes-union-batch-revival`, `notes-union-unretire`: close. `notes-trailer-per-slug`: close as void (unverified, refuter). `notes-sightings-expiry`: group 15. degen test copy: step `child-copies-cleanup`. degen docs/deferred: that repo alone. Old Q2 (feedback log): dropped (refuter).
Owner questions (non-blocking):
- Q1. What does the debt README say about deferred work? (a) Debts hold known gaps; caught tasks go to docs/todo.md or a step. Recommended. (b) Retire the `todo` kind (departs from o15). (c) Leave it.
- Q2. Clean up old child entries? (a) No; the check gates new and edited entries; send mailaudit's index as a `repo:` item. Recommended. (b) One cleanup lane per child. Settle mailaudit's debt shape first. [ANSWERED, owner 15:14 CST Nov 25: "no cleanup will be occuring here per children will need to learn how to clean up after themselves", so (a). The owner-decisions file labels this answer 12.Q3; its text is this question.]
- Q3 (refuter). Should the Seen rule reach child repos? (a) Not now: carry frozen-file and note-shape only; Seen waits for group 15 or goes into the brief's note rules. Recommended. (b) Carry Seen now.

## 13. Skills, mods and themes refresher
Verdict: HOLDS WITH CHANGES
Status: RESHAPED (16:54 review). Re-plan under Q8 (owner 10:38 CST Nov 25: the refresher widens from audit to mechanizing skill steps into checks; K48 and K12) and the check-hygiene plan (owner 16:04 CST Nov 25: grow ci-hygiene into check-hygiene; Sim Manager owns that plan). B13.1 `session-board-task-count` (K8) stands alone and can start now. 13.Q1 and 13.Q2 are answered below.
Start now:
- `session-board-task-count` (A): fix the question box counting tasks that are not running (mods/session-board/hooks/register.mjs). Step 1: confirm the cause on all three gripe cases (e4acf18d, 9cabc97c, dfdaddbf), not 0f96ceda alone (refuter). Test four causes: no `agentId` check at :117; `session.receive` delete at :159-164; `bgTasks` never cleared on clear or resume (:27, :47-59); `taskNotice` reads only the first task id (lib.mjs:360-365). Weigh the safety hole: an agent's background Bash may outlive the agent (session-board-mod-limits.md:54); test that case. `bashBackground` (session-board.test.mjs:1227-1230) needs an `agentId` parameter. Bump plugin.json. State that this gripe is in no queue group and overrides the facts file's fix.
- 9 read-only Explore audits with the `Audit:` marker: 7 skills (ci-hygiene, compliance-check, design-explore, design-review, fresh-prose, ios-apps, plain-english-map) and the 2 mods decision-watch and plain-diff. The impeccable pin check is one REST read of the last `impeccable-sync.yml` run, not an audit (refuter).
Waits:
- One lane per real audit finding, after the audits. ios-apps after K38 (group 11 is dissolved); ci-hygiene after group 21.
- Audit of project-ops, roadmap, waiting-page: after role-plan lanes 3 and 5, if Q1 = a. No act is given for Q1 = b (refuter).
- Skill-fire count (item F) only if Q2 = b.
Close or drop:
- Themes: nothing to refresh. synced/ skills and the ponytail plugin: out of scope. Rewrite the gripe's check-in diagnosis once the cause is confirmed.
Owner questions (non-blocking):
- Q1. Who edits project-ops, roadmap, waiting-page? (a) The role plan (lanes 3 and 5); the refresher only audits after. Recommended. (b) The refresher. [ANSWERED, owner 10:38 CST Nov 25 (Q7), so (a): project-ops, roadmap and waiting-page go to the role lane; compliance-check, ci-hygiene, fresh-prose and similar go to the Consultant's queue.]
- Q2. What does "refresher" deliver? (a) Audit only. (b) Audit plus an on-demand count of Skill calls per skill over 30 days. Recommended. (c) Also a one-page list of when each runs. [ANSWERED, owner 10:38 CST Nov 25 (Q8), none of a, b, c: "a lot of that ought to be mechanizable", so the refresher is audit plus mechanizing skill steps into checks (K48). The skill-fire count and the when-each-runs list are not ruled; K48's plan decides.]

## 14. Spend and token-usage tracking
Verdict: HOLDS WITH CHANGES
Status: STANDS (16:54 review), with one fix: the pause marker is 94%, not 95% (owner 13:12 and 13:16 CST Nov 25). Items: K6 `usage-brake-record` (L1) and K12 (L3 `spend-audit`).
Start now:
- L1 `usage-brake-record`: new decision `usage-brake` rewritten from branch `usage-brake-decision` (draft says 90/94): 94% weekly marker (owner 13:12 and 13:16 CST Nov 25; 95% was the 21:43 CST Nov 24 value), the 21:03 brake shape, the desktop `get_usage` measurement. Say the wind-down parts (save, push, handoff) stay prose, and state the default hard stop (the account limit) instead of asking Q1 (refuter). Folds step `usage-brake-measure-record`. One reviewer read (owner ruling filed).
- L3 `spend-audit`: read-only Explore with `Audit:` marker. Covers `token-spend-sources` and `haiku-spend-source`: spend by day, role, model and repo from transcript `modelUsage` and cloud `get_session` cost. Name the statusLine and mod cost sources (register.tsx:157; refuter).
Waits:
- L2 `usage-brake-guard` waits on L1 and one measurement (refuter): can a mod `tool.call` handler refuse a call, and does it see `start_session`? No PreToolUse hook sees `start_session` (hooks/guard.py:3956-3959), so a guard test at 94 would go green while real starts stay unbraked. Options: brake in the desktop statusline mod (mods/desktop-statusline/hooks/register.tsx:214, :16); or guard covers Agent and Workflow only; or hooks/start_session_audit.py.
- Spend log (`spend-log-per-batch`, `spend-line-format`) waits on Q1.
- Triage edits the roadmap steps; agree one writer with group 15's `step-state-reads-live`.
Close or drop:
- `usage-hook-read-measure` done; `usage-brake-measure-record` and `haiku-spend-source` folded; cut c done; `spend-line-format` dropped if Q1 is a or c. PRs 2662 and 2663 stay closed; archive their branches after L1 merges.
Owner questions (non-blocking):
- Q1. The spend log has no reader left. (a) No per-batch log; an on-demand report from L3's method (departs from restart-plan 3.15). Recommended. (b) Name a reader, then build it. (c) Drop it. Mention the statusLine and mod cost sources first (refuter).
- Q2 (rewritten, refuter). Where does the usage brake live? (a) The desktop statusline mod, if the measurement shows it can refuse. Recommended. (b) guard.py, with an Agent/Workflow-only scope. Old Q1 (hard stop) is now a stated default.

## 15. Records hygiene
Verdict: HOLDS WITH CHANGES
Status: STANDS (16:54 review). Items: K7 (B15.1, B15.2), K26 (B15.3), K39 (B15.4). B15.5 stays a triage act.
Start now:
- `triage-notes-rebuild` (E, PR 3617): drop the 2 slugs already on main (`red-job-not-in-glossary`, `sim-test-check-no-retry`); give the other 26 `Seen: <date> x1`; one read-only sweep that each is still true. Record-writer.
- `notes-sightings-expiry-record` (H1): write the decision from roadmap item `waiting/items/notes-sightings-expiry.json` and PR 1619's draft, adapted to docs/notes/. Record-writer.
- `widening-rule-wording` (G): run now; Q1 is dropped because the Nov 6 ruling was never superseded (refuter). Rebuild the wording hunks of PR 3201 (hooks/question_form.py:356-368); 17 files hold the text, so test-author first, then review.
- `pr-template-copies` (C, PR 3579): move the step name at test_checks_step_scope.py:145 and :462 to the unscoped list. Simpler: delete the second copy and point skills/project-ops/SKILL.md:62 at .github/pull_request_template.md (overlaps group 21 item 4). State whether template line 18's two decision cites should reach child repos (refuter). Fold the duplicate step.
- Triage act, not a lane (B): refresh `roadmap/live/live-work.json` (manual, about 21 list_sessions pages); main's `laneless` (skills/roadmap/build.py:1734) then prints "set to todo" for the 261 steps (refuter).
Waits:
- B code change waits on owner item 894 (`stale-drafts-sessions-source`) and must reuse `lane_live` (build.py:1722-1731), not a second `pr` test (refuter).
- H2 (expiry) after H1. 861 of 1050 notes have no `Seen`, so use the file's git date as a fallback or ask (refuter). H3: wire `--next-debt` and also `--debt-flow` (a fifth pace number; CLAUDE.md says four).
- D (PR 3471 record): docs-only lane on all-repos-switch-together, re-pointed to docs/decisions/standing-merge-grant.md:7. Waits on Q1.
- Triage writes (261 statuses, step fold) wait on the triage lease (group 1 lanes 3-4) unless done by triage now.
Close or drop:
- PR 3470 (A): close; set the step done with one note (refuter). PR 3659 close as `wontfix` (F; log has no reader). PR 3471 close as `replaced`. Hold the closes until group 17's labels land.
Owner questions:
- Q1 (reduced, refuter). All-repos-switch-together: only the stable-branch half is open. (a) Name the 7 granted repos, the rest wait. Recommended. (b) Live for every repo. (c) Retire the record.
- Q2. Two bullets of owner words from PR 3617 have no home (outbox lines 849, 1344). Show them before they are lost? Recommended yes.
- Q3 (refuter). Notes with no `Seen` field: (a) expire by git date. Recommended. (b) Stay forever, so the backlog never shrinks.

## 16. Briefs and queue flow
Verdict: HOLDS WITH CHANGES
Status: RESHAPED (16:54 review). Q23 chose (c) (owner 15:14 CST Nov 25, "approved"): L5 (`pr:N` and `main-green` kinds) is on, beside L4's liveness check (B16.6, B16.7), after group 17's lane A. 16.Q1 is answered; 16.Q2 is still open, owner.
Start now:
- L1 `records-stale-cites` (F): rewrite session-tiers.md:163 and :188; fix cites to closed PR 3262 at lane-brief-from-step.md:24, :31, :47 and docs/debts/notes.md:2152, :2153, :2156 (notes.md takes deletes only: delete them or move each to its own docs/notes file; refuter); delete docs/notes/ends-field-3335-handed.md. One reviewer.
- L3 `heartbeat-rebase` (E, PR 3415): rebase, keep `_nowindow.run` (lint/check_debt_retire.py:139). The reviewer judges the `communicate()` to `wait()` change.
- L6 `brief-rulings-port` (D): one builder ports the 3 files from 30b41d6008..0492e30b5e (PR 3262); the PR's own hooks/test_brief_rulings.py is the proof; no test-author (refuter). Name a caller or record the check abandoned (`building-land-design-or-abandon`).
- L7 `time-pinned-tests` (G): convert by file, test-author only, one mutant per case. Assign tests/guard/s25798-page-item-design.py:351 to this lane or group 19, not both.
Waits:
- L2 roadmap-branch writes (ready-no-queue-wait done; tiny-fixes-b done after L1; re-point backlog-drain's done check; close #3335, #3319): triage or group 1's lock. Name the closed status now: `folded` or `done` only (GLOSSARY.md:99; refuter).
- L4 `hold-cites-live-item` (A): after group 17's label lane (same merge.py:6851-6895 region); Q1 is answered (c). Import `waiting_copy` from hooks/feedback_guard.py; do not move it to lint/layout.py (refuter); check items can be looked up by key. Full review.
- L5 (`pr:N` and `main-green` kinds): ON, since Q1 is answered (c) (owner 15:14 CST Nov 25). Step `queue-score-plus-agent`: after group 1 lanes 3-4; trigger may be stale.
Close or drop:
- PR 3335 (wontfix; owner 17:55 fallback). PR 3319 and step `step-done-check-field`. Step `ready-no-queue-wait`: done (b0fd168070). Step `hold-names-its-ruling`: keep as "later".
- Item H (idle minutes, `Unstarted:` check): the plan hands it to group 1 lane 6, but that lane does not name it. Mark the handoff unknown (refuter).
Owner questions:
- Q1. What gets built for typed holds? The recommendation is changed (refuter): neither incident used a `Waits on:` line. (a) Liveness check only, aimed at step notes and handoff holds that cite page items. (b) Nothing; drop stale holds per the 17:55 fallback. Recommended. (c) Also `pr:N` and `main-green` kinds. [ANSWERED, owner 15:14 CST Nov 25: "approved" on (c) (the liveness check plus `pr:N` and `main-green` kinds on the existing Waits on line).]
- Q2. G4 (reviewer checklist) and G5 (suite scope) have no source text. (a) Drop both. Recommended. (b) Measure round-1 FAIL reasons first. [Still open, owner. No source text for G4 or G5 found in open-work, done-work, owner-decisions or the group 16 plan and refuter.]

## 17. PR label scheme
Verdict: HOLDS WITH CHANGES
Status: RESHAPED (16:54 review). Lane A shrinks to L3 (owner 16:01 CST Nov 25, "definitely down for this": one label sync at `--ready` and `--confirm`, diff-only, type labels only). L1, lane lint writing labels, is "ok" (not needed now) at 16:08 CST. K18 holds Lane A. 17.Q1 is answered. Whether the `replaced` and `batch` label writes stay in Lane A is not ruled; the K18 plan decides.
Start now:
- Lane A `pr-labels-in-merge-tool` (shrinks to L3, see Status; all merge/merge.py code, one lane; 11 open PRs touch it, so edit in new functions): `PR_LABELS` dict, label creation, `replaced` on closed PRs (`close_replaced` :5500-5509), `batch` set by the label sync when `is_integration_pr` (BATCH_PREFIX :7811-7817), type labels via `pr_types` and `sync_labels`. Delete note batch-label-setter-missing. Reviewer.
  - Label creation (refuter): try the add first; on failure create with its description and retry. Verify once whether GitHub's add call creates a missing label.
  - `replaced` (refuter option): drop it from `PR_HOLD_LABELS` (:6851), rewrite pr-ledger.md:66; then `reopen_dropped` (:5560) needs no label strip. Otherwise strip it there.
  - Move `SCREEN_SUFFIXES` into lint/ui_suffixes.py (no imports) and import it from lint/compliance_probes.py (refuter). Name each call site's extra read: lane lint's `scope="lane"` skips `changed_paths` (:3397-3398); `--confirm` diffs one branch (:6088); `pr_files` is called at :8034 and :8510.
  - Reviewer note: `batch` turns a red `none` ledger row into `batch run` (pr-ledger.md:88; refuter). Tests: red on 6ada05f809, via main() with the gh shim.
- Lane B `label-rules-records`: session-tiers.md:87 (add `wontfix` plus a comment naming the ruling), spawn-searches-existing-builds.md, skills/project-ops/templates/brief.md:18, new note docs/notes/unlabelled-close-no-check.md. One reviewer. Parallel with A.
- Close PR 3478 and PR 3097 as `wontfix` now if the label exists (a session act under session-tiers.md:87; refuter).
Waits:
- Rewrite of pr-ledger.md:26 and :94 waited on owner question Q1 (refuter). Q1 is answered: lane lint stays read-only, so no :26 rewrite is needed; whether :94 changes is for Lane A's plan.
- Close PR 3489 and PR 3304 after Lane A merges.
Close or drop:
- PR 3252: close as `replaced` by Lane A's PR (departs from the queue, which had it write `batch`). Stale cites (:6910, :6943, :5559, :5575, :6922). Roadmap steps stay outside the label scheme.
Owner questions:
- Q1 (refuter). May lane lint write labels? pr-ledger.md:26 (coordinator, Nov 10) keeps it read-only; the 18:50 ruling covers type labels only. (a) Yes; rewrite :26. Recommended, since lane lint already writes (merge.py:4299, :4311, :4316). (b) No; write labels at `--ready` and `--confirm` only. [ANSWERED, owner 16:01 CST Nov 25: L3 "definitely down for this" (one label sync at `--ready` and `--confirm`, diff-only, type labels only), so (b); L1 "ok" (not needed now) at 16:08 CST.]

## 18. Combine train and tournament, as one concept
Verdict: HOLDS WITH CHANGES
Status: STANDS (16:54 review). K3 `train-one-concept-records` is Lane 1; the hand-list (B18.2) is a triage act.
Start now:
- `train-one-concept-records` (Lane 1, builds itself): simpler route (refuter). Keep the "Merge alone or combine" bullet at session-tiers.md:114. Rewrite only :116 and :118 (the dry fold is the 8>4>2>1 pairing, combine_train.py:30; the single build is `--build`) and :87 (not :86). Add GLOSSARY.md row `combine train` with `combine tournament` in "Not"; its meaning says "`own-combine-tournament-idea` stays" so check_glossary passes. Cite `ReplacedDocs` by name (now merge/test_lane_lint.py:7527). Delete notes train-bullet-dense.md and train-bullet-three-names.md (optionally train-pre-flight-two-names.md, train-wave-plan-cited-by-path.md). Fix repeats: skills/ci-hygiene/SKILL.md:61, brief-batch-runner.md:13, operating-model.md:121, or keep step slug `combine-tournament`. Reviewer (files a ruling).
- Triage hand-list (B): combine-train-build done (PR 3742); combine-tournament replaced; combine-first-three unknown; batch-runner-scales stays ready.
Waits:
- Closes of PR 3458 and PR 3379 wait on group 17's `wontfix` label (by analogy to the 3489/3304 hold).
- Item F waits on Q1.
Close or drop:
- PR 3458 (members closed; appends to notes.md). PR 3379 (superseded by the freeze block at combine_train.py:20; a hand-built combine can print `merge.freeze_lines`). PR 3252: group 17. facts:704's "red cases" label for PR 3742 is wrong.
Owner questions (non-blocking):
- Q1 (re-asked on the right basis, refuter). Item F as written is a false premise: the dry fold drops only clashing members (combine_train.py:180-193); fast checks mark only the leading tip. The real gap is "drop a failing member by name" (session-tiers.md:111). Build now? (a) Wait for the first real backlog of 10+ ready drafts. Recommended. (b) Build now.

## 20. One session per PR
Verdict: HOLDS WITH CHANGES
Status: RESHAPED (16:54 review). Lane B `one-session-guard` is N31 in open-work (the takeover remedy build: the refusal and the `Session:` line). Lane A `one-session-records` needs the triage lease (record-branch writes).
Start now:
- Lane A `one-session-records` (I1, I4): close PR 3231 as wontfix after pushing `archive/lane/one-owner-per-pr`. On the record branch, replace step `one-owner-per-pr` with `one-session-per-pr`; rewrite ruling `own-788-b-interim-review-later` in place; new note docs/notes/session-trailer-cloud-only.md. Record-branch writes need the triage lock. No change from the refuter.
Waits:
- Lane B `one-session-guard` (I2) waits on Q1. Simpler route (refuter): put the session check inside `ready_push_hit`'s row loop (hooks/guard_merge.py:599-610) and apply the CI-off `continue` to the ready verdict only; one function, one read. Files: hooks/guard_merge.py, hooks/guard.py (:284, :6375-6377), hooks/test_guard.py, new tests/guard/s<N>-one-session-per-pr.py on the s43740 fixture, docs/decisions/one-session-per-pr.md.
  - Added (refuter): a session with no key must pass and read nothing (`own_session_link` returns False with no id, merge.py:8008-8012), so add that green control. State which incident shape it guards: if triage's builder pushed through the merge tool, the guard exempts it (G3). Order or merge with group 21 item 1, which edits the same CI-off skip (guard_merge.py:592). Under Q1 (a), `override.session_key()` needs a payload argument; the merge CLI stays cloud-only.
Close or drop: PR 3231; step `one-owner-per-pr`; interim ruling (rewrite). Four steps (`combined-pr-recipe`, `file-clash-helper-gap`, `hand-made-worktree-vs-red-run`, `release-check-vs-batch-head`) only mention the old slug: re-point text. I4: no defect.
Owner questions:
- Q1. Which session key do local sessions use? (a) A `Session:` line with the payload id at PR creation; widens `pr-create-session-link` (departs from "MCP create tool only"). Recommended. (b) Key on who owns the branch's worktree (`.git/session-homes`). (c) Cloud only; fires on almost no push.
- Q2. Takeover remedy: (a) send the change to the owning session; owner or coordinator replaces the `Session:` line. Recommended. (b) The refused session replaces it itself.

## 19. Guard precision and small keepers
Verdict: HOLDS WITH CHANGES
Status: RESHAPED (16:54 review).
- Lane A `report-claims-cite-run` shrinks to the bare-check half of PR 2851, rebuilt from main as a refusal (owner 15:38 CST Nov 25, "G1 approved"; 16:01 CST, G3 approved ("sure"): every check run through verdict). The claim half is out. PR 3244 is placed by neither the owner nor the review.
- C4 replaces PR 2869 and leaves group 19: close PR 2869; flag a PR red when its owner lane is not live; an "owner grant" act for PRs held after round 3 (owner 16:01 CST, "approved"). The review names no new home.
- 19.Q2 and 19.Q4 are answered below.
Start now (all parallel; the plan said 7 lanes but listed 8):
- `guard-observe-record` (#3653): drop `ask_command()` (ended by `guards-never-ask`), point the mechanism at the existing `noted` calls (hooks/guard.py:2246, :3917, :3923). Markdown; fresh reviewer. Lane A no longer waits on it (refuter).
- `fence-marker-skip` (#3339): rebuild from main; `marker_scan` at hooks/guard.py:4334, `opens_fence` shared_names.py:169; green control for an unfenced `Round N of 3`. Its base is #3286's branch: close #3286 or confirm main has `_MARKER_ROWS` (guard.py:4324). Run in series with lane A (guard.py conflict; refuter).
- `stale-snapshot-warn` (#3370): merge main; move its notes lines to docs/notes. `page-budget-clock` (#2933): fake clock at tests/guard/s25798-page-item-design.py:352 (assign it here or to group 16, not both). `limits-census` (#2884): merge main; close #2861 after an Explore check of its 4 record lines. `done-check-count` (#3319): count bad fields on origin/roadmap first; at 0 close and file a note. `guard-cases-vs-base` (#3656): merge main, drop its docs/records.md edit; #3660 follows in series (both touch checks.yml).
- Lane A `report-claims-cite-run` (shrinks to the bare-check half of #2851, see Status; was #2851 then #3244): merge main into each and ship as reviewed refusals (refuter; no `noted` for the Stop check, which has no log path: report_guard imports no logger). Add the half the plan missed: #2851's `bare-check` refusal (hooks/guard_stream.py +231, tests/guard/s43701, s39497). Files also include hooks/guard.py, hooks/pass_claim.py, merge/merge.py, settings.json. Move debt-file lines to docs/notes/<slug>.md.
Waits: lane A in series with #3339 and group 7 (lint/report_guard.py). #3660 after #3656. Use `noted` for these two later via the one-line flip PR in #3653.
Close or drop: #3380 (flag not on main); #2928 (superseded); #2861 (fold into #2884); #2869 if Q2 = a. Triage updates steps `owner-override-one-route` and `base-hash-on-base`. Record `guard-outcome` for the `readonly-shell-write` false alarm on `2>&1`.
Owner questions (non-blocking):
- Q1. #3409 (batch macOS jobs on the Mac; carries ruling R58): (a) close. Recommended. (b) Rebuild for every PR run.
- Q2. #2869 (ledger round ages; "72 h stays" contradicts `own-572-a`): (a) close and drop the step. Recommended. (b) Re-measure, flag at max. (c) Re-measure, flag at p90. [ANSWERED, owner 16:01 CST Nov 25: C4 "approved": close PR 2869 and replace it with C4 (see Status). Not one of a, b, c as written.]
- Q3. Owner-override-one-route leftover (judged `opus`/`?` and relay routes): keep main's behaviour and have triage fold the step. Recommended. Departs from the step's note.
- Q4 (refuter). Does goal v6 (observe mode) cover rules already reviewed as refusals? (a) No; ship as refusals, flip later. Recommended. (b) Restart as `noted` lines; needs report_guard to import `guard_core.record`, widen the #3653 record, and an owner ruling crossing `guard-remedy-not-to-owner`. [ANSWERED, owner 15:38 CST Nov 25: "G1 approved (rebuild as a refusal)", so (a).]

## 21. Repos get claude-settings automatically
Verdict: HOLDS WITH CHANGES
Status: MERGED with group 12 into one child-repo series (16:54 review; reasons under group 12). A `ci-off-wake` is K14 (waits only on PR 3872).
Start now:
- A `ci-off-wake` (item 1): simpler route (refuter). In `watch_pr` (hooks/ci_wake.py:614-636) call `guard_merge.pinned_required(where)` (hooks/guard_merge.py:292-302) once before `wait_for`; under "none" return `CI none on <sha7>: merge.requiredChecks "none"` and list no runs. No base ref, no stdout wrap. It reads the checkout stamp, not origin/<base>; extend `pinned_required` if origin is wanted. Files: hooks/ci_wake.py, hooks/test_ci_wake.py, ci-wait-reads-run-status.md, private-repos-no-ci.md. Reviewer. Only an exact "none" means CI off.
Waits:
- B `no-ready-checks-line` (item 2), on Q1: give the no-list case its own neutral line beside `READY_NO_CHECKS_LINE` (its text says "draft step", and the guard reads it, hooks/guard_merge.py:2338; cheap-lints:9-10). Keep "no stamp.json" as unknown. Re-point lint/test_cheap_lints.py:162 and :6, merge/test_lane_lint.py:4801 (F7), usage merge/merge.py:269, docstring :5614. May conflict with branch `confirm-needs-proof` (0722f73403) on merge.py.
- C `page-no-stamp-line` (item 3), on Q2: skills/waiting-page/stale_pages.py:550-553; re-point test_stale_pages.py:3812, :3837, :3852; rewrite page-stale-publish.md:18, :35.
- D `ci-hygiene-stable-pin`, on Q3: not docs-only (refuter). Also rewrite `action-pins-follow-sessions` and say what the pin check does under `@stable` (hooks/action_pin.py:11). If Q3 = yes, "bump frozen pins" in home, degen, mailaudit, ios-adblock moves them to `@stable`.
- E `roster-local-ids`: fold into role-plan lane 3a (refuter). Other-repo lanes (copy deletions, home roster rename) each need an owner grant for that repo.
Close or drop: item 4 (PR body check; lines are optional). Folded case "CI wake fires with no news" belongs to group 4. Home `ready-mcp-mark-guard` case stays with its gripe.
Owner questions (non-blocking):
- Q1. Exit for cheap-lints and `--fast-checks` with no readyChecks: (a) draft-step line, exit 0; (b) same line, exit 2. Recommendation changed to (b) (refuter): the Banchi gripe asks for a loud refusal. Departs from `bin/cheap-lints:15` only under (a).
- Q2. May page-stale-publish:18 change from "prints nothing" to an unknown line? Recommended yes (one line per session start in four repos until a republish).
- Q3. Confirm the 19:22 principle (defaults in claude-settings, repo files override), slug `repo-files-override-defaults`, and name `action-pins-follow-sessions` (refuter). Recommended yes.
- Q4. Main-ref git hook: (a) session start prints one line from `githooks/main-ref/install.sh --check`. Recommended. (b) Installs it. (c) One `core.hooksPath`.
- Q5. Which of the other 10 repos adopt claude-settings? Recommended none now.

## Owner questions, all groups
None blocks a start-now lane. Format: group.question: ask. Options. Recommendation.
- 2: Draft `--confirm` takes `--ready`'s path? (a) two paths, (b) collapse. Rec (a). Optional.
- 3.Q1: Brief line: (a) drop reset only, (b) also drop checkout/restore. Rec (b).
- 3.Q2: Own-lock proof: (a) `agent_finished` with transcript check, (b) `own_lock_rule` False by default. Rec (b) (refuter).
- 5.Q1: Relay Banchi map-fix and readyChecks items: (a) relay, (b) claim step runs map-fix, (c) leave. Rec (a).
- 6: Compile take when git is unreadable: (a) grant, (b) refuse. Rec (a).
- 7.Q1: Paused repo send: (a) `paused:` field, (b) re-kind as note. Rec (a). [ANSWERED, owner 11:08 CST Nov 25: "approved", (a).]
- 7.Q2: Burst of go-aheads: (a) keep rule, (b) one item covers a run. Rec (b).
- 7.Q3: Skip `NOTICE_FRAMES` in capture: (a) yes, (b) tag by tag. Rec (a).
- 7.Q4 (refuter): Keep the " (rule reports-order-of-labels)" suffix? (a) keep, reword only, (b) owner rules a change. Rec (a).
- 7.Q5 (refuter): Count source for the 10:42 loosening gate: (a) transcripts, (b) waive. Rec (a). [ANSWERED, owner 12:22 CST Nov 25: "sure", (a).]
- 8.Q1 (conditional, refuter): Delete a stray folder; ask only if banchi `huskNames` misses it. (a) list only, (b) remove ignored-only strays. Rec (b).
- 8.Q2: Re-run `janitor/install_launchd.py` to rewrite the nightly plist? Rec yes.
- 9.Q1: "Replace the live answer" means the answer group only? Rec yes (alternative overwrites `context`). [Still open, owner; the 14:12 CST Nov 23 ruling does not settle it.]
- 9.Q2: Retry form: click-bound control or automatic. Rec click-bound. [Still open, owner, on the form; the 14:20 CST Nov 23 ruling picks neither.]
- 11.Q1: Receivers that pass: (a) "a standing session", (b) coordinator and triage. Rec (a); departs from the 13:19 list. [Still open, owner; goes with N5.]
- 11.Q2: "Change its task": (a) refuse only new unrelated work, (b) literal. Rec (a). [Still open, owner; goes with N5.]
- 11.Q3: Move the iPhone 18 Pro to iOS 27.2 too: (a) yes, (b) no. Rec (a). [Superseded by Q19, owner 14:46 CST Nov 25: runtime is dynamic.]
- 12.Q1: Debt README: (a) known gaps, tasks to todo.md/steps, (b) retire `todo`, (c) leave. Rec (a).
- 12.Q2: Old child entries: (a) no cleanup, (b) one lane per child. Rec (a). [ANSWERED, owner 15:14 CST Nov 25: no cleanup in children, (a).]
- 12.Q3 (refuter): Seen rule in child repos: (a) not now, (b) now. Rec (a).
- 13.Q1: Who edits project-ops, roadmap, waiting-page: (a) role plan, (b) refresher. Rec (a). [ANSWERED, owner 10:38 CST Nov 25 (Q7): (a), role lane.]
- 13.Q2: Refresher output: (a) audit, (b) plus skill-fire count, (c) plus list. Rec (b). [ANSWERED, owner 10:38 CST Nov 25 (Q8): none of a, b, c; audit plus mechanizing skill steps (K48). Skill-fire count not ruled.]
- 14.Q1: Spend log with no reader: (a) on-demand report, (b) name a reader, (c) drop. Rec (a); departs from restart-plan 3.15.
- 14.Q2 (refuter): Usage brake home: (a) desktop statusline mod (after measuring it can refuse), (b) guard.py, Agent/Workflow only. Rec (a).
- 15.Q1 (reduced): all-repos-switch-together: (a) name the 7 granted repos, (b) live for all, (c) retire. Rec (a).
- 15.Q2: Show the 2 owner-word bullets from PR 3617 (outbox lines 849, 1344) before loss? Rec yes.
- 15.Q3 (refuter): Notes with no `Seen`: (a) expire by git date, (b) stay. Rec (a).
- 16.Q1 (rec changed, refuter): Typed holds: (a) liveness check on step notes and handoff holds, (b) nothing, (c) plus `pr:N`/`main-green`. Rec (b). [ANSWERED, owner 15:14 CST Nov 25: "approved" on (c).]
- 16.Q2: G4 and G5 have no source: (a) drop, (b) measure first. Rec (a). [Still open, owner; no source found.]
- 17.Q1 (refuter): May lane lint write labels (rewrite pr-ledger.md:26)? (a) yes, (b) only at `--ready`/`--confirm`. Rec (a). [ANSWERED, owner 16:01 CST Nov 25: L3 approved, so (b); 16:08 CST L1 "ok" (not needed now).]
- 18.Q1 (re-based, refuter): "Drop a failing member by name" in the train: (a) wait for 10+ ready drafts, (b) build now. Rec (a).
- 19.Q1: #3409: (a) close, (b) rebuild. Rec (a).
- 19.Q2: #2869: (a) close and drop step, (b) re-measure at max, (c) at p90. Rec (a). [ANSWERED, owner 16:01 CST Nov 25: C4 "approved": close it, replace with C4.]
- 19.Q3: Owner-override-one-route leftover: keep main's behaviour, triage folds the step. Rec yes.
- 19.Q4 (refuter): Goal v6 covers already-reviewed rules? (a) no, ship refusals, (b) restart as `noted`. Rec (a). [ANSWERED, owner 15:38 CST Nov 25: "G1 approved (rebuild as a refusal)", (a).]
- 20.Q1: Local session key: (a) `Session:` line with payload id, (b) worktree owner, (c) cloud only. Rec (a).
- 20.Q2: Takeover remedy: (a) owning session or owner hands over, (b) refused session replaces the line. Rec (a).
- 21.Q1 (rec changed, refuter): No readyChecks exit: (a) exit 0, (b) exit 2 loud. Rec (b).
- 21.Q2: Page freshness unknown line at session start: Rec yes.
- 21.Q3: Confirm the 19:22 principle, name `action-pins-follow-sessions`: Rec yes.
- 21.Q4: Main-ref hook: (a) print a check line, (b) install, (c) `core.hooksPath`. Rec (a).
- 21.Q5: Other 10 repos adopt claude-settings? Rec none now.
Dropped by the refuters (code or a ruling answers them): 4 Q1; 7 (none); 10 Q1 and Q2; 12 old Q2 (session-tiers.md:15); 15 old Q1 (Nov 6 ruling); 14 old Q1 (stated default).

## Cross-group clashes
- merge/merge.py (11 open PRs touch it): 2 (confirm, preview, `draft_step`), 3 (`cut_local`), 5 (`commit_claim`, `pre_ready_rows`), 12 (next to `undo_check`), 16 L4 and 17 (labels, :6851-6895), 21 B (:5620, `READY_NO_CHECKS_LINE`). Order: 17 Lane A before 16 L4; 17 takes all label code in one lane; 2's two lanes touch different functions; 5 lanes touch different regions; 21 B may conflict with `confirm-needs-proof` (0722f73403).
- hooks/guard.py and hooks/guard_core.py: 6 (A2 :5383-5640), 10 A and C (`refuse()`), 19 (#3339 and lane A's +95), 14 L2 option. Order: 19 #3339 in series with lane A and group 7; 10 C rebases on the "override on refusals" gripe; 6 and 10 both clear of 19 only if run apart.
- lint/report_guard.py: 7 D and 19 lane A. Series.
- hooks/guard_merge.py CI-off skip (:592): 20 Lane B and 21 A. 21 A's refuter route only reads `pinned_required` (no edit), so the clash is mainly with 20; order them or merge them.
- janitor/sweep.py and janitor/test_sweep.py: one series (group 8 is the base; it takes 3's two lanes, B6.2's `derived_data_pass` and N27; see the Status of groups 3 and 8). Order: 8 A first; 8 D after B; 8 C after A merges; 3's lanes touch different functions.
- hooks/git_reads.py: 8 A then B (rebase B). PR 3572 edits the same region as 8 B.
- tests/guard/s39497-load-brake.py: 6 (PR 3789, the dropped A1). Name a merge order. 6 A2 before `lane-lint-load`.
- .github/stamp.json: 5 Lane B and PR 3871 (expect a conflict; second merges main first). PR 3871 then 3872.
- docs/decisions/session-tiers.md: 16 L1 (:163, :188), 17 Lane B and 18 (:87), 18 (:116, :118). Land 18's Lane 1 small and early; 17 B and 18 both edit :87.
- GLOSSARY.md: 12 (:42), 16 (status list :99), 18 (new row).
- skills/ios-apps/SKILL.md and bin/sim-*: 11 B (K38), the Q19 pin rewrite (it replaces 11 C and D), 6b A4 (:71, compile queue), 13 audit. Order: 13's ios-apps audit after K38; 6b A4 after group 1's lease tool. The old order "11 D then 11 C" and D's `bin/sim-lease` fallback are void: Q19 supersedes both.
- skills/waiting-page and hooks/feedback_guard.py: 9 and 7 B against group 1 lane 5 (PR 3270). Order unknown; 16 L4 imports `waiting_copy` from feedback_guard.
- lint/check_record_slugs.py: 12 I1 and I3, 15 H2 and H3. Order 12 first; 12's Seen part waits on 15.
- Roadmap-branch writes and the triage lock (group 1 lanes 3-4): 14, 15 (261 statuses), 16 L2, 18 B, 19 steps, 20 A. One writer; triage does them. 14 and 15 both rewrite stale in-progress steps.
- PR closes that wait on group 17's `wontfix` label: 15 (3470, 3471, 3659), 18 (3458, 3379). 3252: 17 closes it, 18 hands it over. 3319: 16 closes, 19 counts first (same outcome at 0).
- tests/guard/s25798-page-item-design.py:351: 16 L7 and 19 #2933. Assign to one.
- hooks/precompact_handoff.py, hooks/local_time.py: 7 only. mods/session-board: 13 only. sendmessage judge: 11 A (now N5) and group 1 lane 5.
- lint/test_cheap_lints.py and `bin/cheap-lints`: 5 (exit 2 on purpose) and 21 B (exit change). Settle 21 Q1 first.
- docs/decisions/private-repos-no-ci.md: 9 (PR 3863) and 21 A.
