# Prior-work facts for claude-settings gripes

Facts only, from haiku Explore scans (PR states read by REST). One section per gripe, named by its bold name in claude-settings-gripes.md. The sort says where the gripe lives now.

Scan cost, T1 trial (2026-11-23): 671,702 haiku tokens for 7 scans (about 96k each, 80-255 s each), plus 69,343 Sonnet tokens for the facts file.

## Parallel agents share one scratchpad, unguarded (T1)

- Scanned: 2026-11-23 11:52-11:56 CST
- Sort: part A completed (PR 3801); part B parked for the owner
- PRs: 3801 merged (known) "Make scratchpad-owner match the real scratchpad path and refuse overwrites"; 3816 open draft "scratchpad-owner: file-form overwrites refused; test pins for the 2026-11-23 rulings" (updated 17:43 UTC 2026-11-23); 2023 merged "an agent asks before it runs or overwrites another agent's scratchpad file"; 3013 merged "scratchpad-owner refuses rm and mv of a folder another agent wrote".
- Branches: scratchpad-overwrite-refuses (head of 3816); scratchpad-cp-keeps-writer(-2), scratchpad-owner-debts(-2), scratchpad-owner-record-2, scratchpad-asks-to-refusals, scratchpad-commit-msg-owner, oc-scratch-tests; archive copies of three older ones.
- Rulings: decision scratchpad-owner:5 (ask on overwrite is false: see decision scratchpad-owner, the rule refuses an overwrite; owner ruling own-896-897-glued-amp-b, 2026-11-16, known); scratchpad-owner:38 (one scratch folder per agent rejected: a brief cannot name a folder; owner to rule).
- Open point: PR 3816's title says "test pins for the 2026-11-23 rulings", so the owner may already have ruled part B on 2026-11-23; the part B entry in the owner-decisions file may be stale. Not confirmed.

## PR merged after the merge tool refused it (T1)

- Scanned: 2026-11-23 11:52-11:56 CST
- Sort: part 1 and part 2 parked for the owner
- PRs: 3803 open draft (known) "Judge the desktop app's auto-merge switch like any merge"; 3687 merged 2026-11-20 (known) "Owner-yes gate covers auto-merge"; 3018 closed unmerged draft "Refuse auto-merge, a gh api undrafted PR create, and a lane's ready mark"; 1763 closed unmerged draft "Refuse Claude's auto-merge in every form it can write".
- Branches: app-auto-merge-gated (3803); auto-merge-refused, -v2, -v3; merge-unreviewed-head, merge-unreviewed-guard-head.
- Rulings: no-merge-during-batch-ci:48 (the guard judges enable_pr_auto_merge on the head at call time only; a later push can fire an armed auto-merge); act-in-place:17 (the guard reads words, so "enable auto-merge" passes).
- Missed: PR 3770 (the clash PR), decision standing-merge-grant. Missed by the scan (known).

## Tracked files deleted in a live agent worktree, cause unknown (T1)

- Scanned: 2026-11-23 11:52-11:56 CST
- Sort: parked for the owner
- PRs: 2783 merged draft "a dead-host agent lock keeps its tree unless the agent finished"; 1484 closed unmerged draft "a merge or sweep never frees a lock whose agent is alive"; 1483 closed unmerged draft "agent child trees kept while their agent worktree lives"; 720 merged draft "keep build folders while a process runs in the agent worktree".
- Branches: none on point (near: tmp-sweep-skips-live-runs, archive/wt-reap-delay).
- Rulings: when-a-worktree-may-be-removed:25 (after a cut-short remove, `_restore_cut_short` writes deleted tracked files back from the index, never --force); :5 and :28 (a dirty tree is never reaped; owner grant 2026-10-13 keeps the dirty test).
- Code: the 10 s `git worktree remove` limit at janitor/sweep.py:2695-2696 (known); restore built in commit 364f4f52b0 (2026-10-15, no PR found); the agent-end route passes a live host lock once the agent is proven finished (sweep.py:1016-1017), so a live-owner refusal changes that route.
- Missed: debts sweep-no-deadline-many-trees and own-lock-frees-quiet-running-agent (PR 1484 is on the second topic). Missed by the scan (known).

## Agents run `git reset --soft` in their own worktree, and no guard stops it (T1)

- Scanned: 2026-11-23 11:52-11:56 CST
- Sort: parked for the owner (options a, b, c)
- PRs: 3800 open draft (known) "Refuse an agent's git reset that moves HEAD, and a forced checkout or switch"; 2880 closed unmerged draft (known) "Refuse an agent's git reset that names a commit"; 1242 merged "Shared-tree guard: treat git reset --merge and --keep like --hard"; 1039 merged "Close three git-act guard gaps: switch -f, $(pwd) deletes, git clean in a lost primary".
- Branches: agent-reset-refused (f00f781, head of 3800); agent-git-reset-refused and archive/agent-git-reset-refused (c227944, head of 2880).
- Rulings: agent-worktree-discard-is-noted:9 (an agent-owned worktree discard "stands", known) and :47-49 (checkout -f "ask in a linked worktree" is false: see decisions agent-worktree-discard-is-noted and guards-never-ask, a whole-tree discard is denied in a shared and in a hand-made worktree); agents-get-standing-rules:7 (agents may not run git reset is false: see decision agents-get-standing-rules, only discarding resets, a path checkout and restore are banned, and only outside an agent worktree) - new, and it supports option (a).
- Open point: PR 3800's body does not say it reads sh -c, bash -c or eval wrappers (PR 2880 did).

## Test browser asked for the owner's keychain password (T1)

- Scanned: 2026-11-23 11:52-11:56 CST
- Sort: completed (PR 3799)
- PRs: 3799 merged (known) "Refuse a Chromium launch with no mock keychain; add a shared render tool"; 3804 merged "Record three notes from the keychain guard merge".
- Branches: none.
- Rulings: render-browser-no-keychain:1, :12 (guard `browser-keychain` refuses a launch without both switches), :27 (cites this gripe); shoot-is-one-shared-command:17 (`shoot` passes both switches).

## Worktree removed while its lane ran (T1)

- Scanned: 2026-11-23 11:52-11:56 CST
- Sort: parked for the owner (already solved on main, two questions)
- PRs: 132 merged (known) "Sweep an orphaned TCP listener, and check for a live process before removing a worktree"; 3685 merged "Never reap a branch a live session checks out"; 3724 closed unmerged draft "Add red cases: sweep must keep a run dir a live process holds"; 1479 closed unmerged draft "Agent-end reap removes a finished agent's idle tree that has no process left"; 1484 (see above).
- Branches: none.
- Rulings: when-a-worktree-may-be-removed:44 ("No live session and no process may be inside"), :93 (names janitor/sweep.py decide_worktree); gripe-loop:25 (names when-a-worktree-may-be-removed as the rule for this gripe); build-dirs-reaped-at-agent-end:26.

## waiting-page merge (T1)

- Scanned: 2026-11-23 11:52-11:56 CST
- Sort: parked for the owner (three questions)
- PRs: 2424 merged 2026-11-09 (known) "Waiting page: merge another account's page copy into a live page"; 3270 open draft "Each Send wakes the page writer, which exports the git copy" (the stranded build of ruling own-757-a); 1287 merged "the page writer exports the waiting copy after a page write"; 1107 merged "Keep a copy of each waiting page in the repo"; 3530 merged "Export keeps all six waiting collections append-only".
- Branches: archive/handoff-fan-code-waiting-page; export-page-cookie-linear; prose/waiting-page-skill-text-fixes; updatedat-not-future; waiting-page-answers-before-items; waiting-page-receipt-chat-case; waiting-copy-backup-only.
- Rulings: relayed-grant-read-from-page:63; local-time-central:30, :33, :34 (updatedAt write checks).
- Missed: decision waiting-data-in-repo (the scan's grep hit its 10-line cap). Missed by the scan (known).

## T2 scan (2026-11-23)

## Replies can name Home Assistant's old page paths (T2) - SOLVED: claude-settings PR 3683 merged 2026-11-21 "Flag old Home Assistant page paths in replies"
- PRs: claude-settings#3683 merged; degen#767 merged "paths-check fails on Home Assistant's old page paths".
- Branches: none. Rulings: guard-remedy-not-to-owner:202, :204, :205 (a `/hassio/...` path opens nothing; name the page as `/<app slug>`; code spans not checked).
- Unknown: whether the guard code is live (not read).
## A spawner lists work as waiting when only a shared file blocks it (T2) - READY (re-sorted 12:10 CST; see batch 2)
- PRs: claude-settings#3684 merged "Unstarted reasons name a shared file"; #3703 merged "Debt and notes from #3684 review"; #622 merged "Keep sessions moving on ready work, and name what waits"; #643 merged "Start a safe follow-up the session found without asking"; #3053 closed unmerged "A ruled step with no lane is the coordinator's queue"; #1362 closed unmerged "List ready-not-started steps in the roadmap build".
- Rulings and debts: guard-remedy-not-to-owner:57 (the Unstarted refusal applies when an item waits on another lane's PR and names no shared file); debt unstarted-bullets-share-a-file:3; debt unstarted-guard-held:3 (no check refuses an omitted ready step); stalled-steps:38 (the Unstarted refusal is held until a re-measure); session-tiers:150.
- Why the owner's call: PR 3684 accepts a named shared file as the reason, which is exactly the gripe's case; the fix (also name what started meanwhile) tightens a refusal that decision stalled-steps:38 holds until a re-measure. Question: lift the hold and tighten it, or keep it held?
## A restart prompt is handed over unchecked against the rulings it cites (T2) - READY (no prior fix; no ruling reversed)
- PRs: claude-settings#240 merged "guard: force push is stale-safe, not asked"; #3580 open draft "Force-push guard: remedy names the sha lease form" (also serves "Refusal after a rebase does not point to the sanctioned push"); #2932 closed unmerged "A coordinator's pick cites a ruling before send_message carries it"; #3111 closed unmerged "Deny a lane start with no cs-step tag"; #2250 merged "a lane create_session must carry model and source_url (lane-start-settings)". No PR checks a restart prompt.
- Branches: restart-plan, archive/draft-pr-guard-heredoc-restart, lane-start-checks-open-pr, lane-start-overlap-check, lane-start-tags-cs-step.
- Rulings: stale-safe-force-push:5; agent-model-cap:176 (lane-start-settings refuses a create_session tagged cs-build:lane), :202 (`bin/lane-start <slug> <topic> <grant-line> <brief-file>`); session-tiers:60; debt note stale-safe-force-push-sha-lease (notes.md:523).
## Xcode DerivedData left behind (T2) - READY (no prior fix; consistent with decision build-dirs-reaped-at-agent-end)
- PRs: claude-settings#720 merged "Keep build folders while a process runs in the agent worktree"; #3696, #3708 merged (leftover-temp sweep tier); #2783 merged; #1234 merged "Remove the repo reaper from the sweep"; #3625 merged. None names DerivedData of removed worktrees.
- Rulings: build-dirs-reaped-at-agent-end:8 (agent-end reap deletes build folders incl. DerivedData), :46 (the janitor skips registered worktrees; agent-end reap is the only tier that frees their build folders); when-a-worktree-may-be-removed:54; an-agent-outside-its-home-tree-must-stop:40.
## Janitor sweep calls a worktree "dirty" when its only extra files are copies of remote files (T2) - READY, partly in work (open draft claude-settings#3572)
- PRs: claude-settings#3572 open draft "Delete the 200-path cap in the pushed-copy proof; bound it by the hook's own timeout (census row H17)"; #2908 closed unmerged (earlier form); banchi#1122 merged "pre-commit: run the QR scan with the repo venv"; #1998, #3685, #2783 merged.
- Branches: banchi origin/design-mock/feature-ideas (11a91ebd, the branch the PNG copies match); no claude-settings branch on point.
- Rulings: build-dirs-reaped-at-agent-end:16, :32.
## Janitor `--attended` run removes no merged worktree (T2) - READY
- PRs: claude-settings#218 merged (unattended merged+idle 1h), #594 merged draft (merge tool removes merged worktree), #300, #590 merged; #1484 closed unmerged draft; #3670 merged. No open PR or branch changes the attended idle wait.
- Branches: archive/sweep-fast, lane/sweep-one-clock, sweep-lock-age, sweep-contains-lane-branch.
- Rulings: when-a-worktree-may-be-removed:5 (1 h for unattended --confirm), :7 (merge tool calls --fast --attended for one tree, no idle wait). A fix that drops the wait for --attended matches :7's intent; check :5 does not bind attended runs.
## Live pin falls behind with no log line (T2) - READY (open part: held refresh lock exits silently)
- PRs: claude-settings#3071 closed unmerged draft "SessionStart logs each skip of the live pin update" (the fix once tried); #568, #3796, #933 merged; #3702 open draft (stale live file rebuilt on page build); #2473 closed unmerged.
- Branches: session-start-pin-skip-log, archive/handoff-session-start-pin-skip-log, archive/live-pin-b.
- Debt: refresh-lock-untested:3 already names the gap (held lock, start exits quietly, no log). Degen notes:250 same pattern.
## Session checkouts go stale (T2) - READY (warning half merged; fast-forward half not)
- PRs: #281, #58, #53, #282 merged (session_start warns when behind origin); #3073 closed unmerged draft (guards read config from origin/main blob); #1729 closed unmerged.
- Rulings: stale-install-cost:1, :9; an-agent-outside-its-home-tree-must-stop:58. No debt.
## `verdict` prints SKIP for a Playwright file that has skipped cases (T2) - READY
- PRs: claude-settings#1006 merged (SKIP with a skip count; the behaviour gripped), #3705 merged (zero tests fails); banchi#1010 merged.
- Debts: verdict-skip-label-false-alarm:3 (label text trigger, a sibling false alarm), notes:1099 verdict-skip-stray-text. Fix likely joins that debt.
## Orphan agent worktree with unique work outlives its session (T2) - PARTLY SOLVED for its instance; rule half READY
- The instance: banchi origin archive/inventory-red-nov11 (85d6bd76, 2026-11-21 15:27 CST) holds app/tests/inventory_red.spec.ts, the file the gripe calls on no branch. UNKNOWN whether pushed before the gripe.
- PRs: claude-settings#145, #449 merged; #1479, #2194, #1483 closed unmerged drafts (agent-end reap tries); banchi#434 merged.
- Rulings: when-a-worktree-may-be-removed:44 (must be clean and pushed); the-janitor-is-one-machine-wide-sweep:8 (Banchi keeps its own tier 2).

## T2-T3 scan, batch 2 (2026-11-23)

## A spawner lists work as waiting when only a shared file blocks it (T2) - READY (re-sorted 12:10 CST from OWNER'S CALL)
- Why re-sorted: stalled-steps:38 and debt unstarted-guard-held hold a different check (a step omitted from `Unstarted:`). This gripe checks the stated reason. PR 3684 (merged, `lint/report_guard.py`) already refuses a wait on a PR with no shared file; three of the five 11:37 CST waits named a file they did not share and passed, so the fix extends PR 3684's check. No ruling reversed.
## Local roles for app-started sessions (T2) - SOLVED, mostly (confirm residue)
- Doc half: session-tiers:192 now names `CS_SESSION_ROLE` in a Desktop session's environment. Open (a): #3690 merged 2026-11-20/21 "Audit start_session for a role env and the model cap"; start-session-not-pretooluse:13 names the env key. Open (b): #3700 merged 2026-11-21 "a resume or compact start keeps the session role file". Also #3389, #3682 merged.
- Residue in work: #3709 open draft (role launcher read passes self-role-claim; reason stops sending a session to the owner). Branches role-guard-plumbing-bypass(-build*, -tests*), self-role-help-passes.
## Spawned sessions do not know who the page writer is (T2) - NOT CLAUDE-SETTINGS as written (premise stale; fix reverses a ruling)
- Cause in the gripe is stale: #3560 merged 2026-11-16 "Sessions get the roster at start" (session-tiers:242 one roster on the roadmap branch; :170 session_start calls own_session.py merge-role). Degen's SessionStart said Degen's roadmap ref has no roster with standing rows: that is Degen triage's data to write.
- Fix as written (ids in briefs) reverses brief-ids-in-roster:7 (#3352 merged refuses a lane brief naming a session id). #2049, #2661 closed unmerged.
- Flag to Degen: write the Standing sessions rows on its roadmap ref.
## One page in two accounts (T2) - READY
- Debt live-pages-first-link-only:1,3 names the reader half. No PR or branch for shared-item-numbers. Adjacent: claude-settings#2424 merged draft (merge another account's page copy), #3794 merged, #3270 open draft (Send wakes page writer, exports git copy), #3578 open draft; home#743, #597 merged (both accounts registered).
- Rulings: waiting-data-in-repo:11 (`waiting_page(root, account)` reads that account's link, else first), :19. Related parked owner entry "Unread answers, with Stale git copy of a page".
## start_session from a non-git folder (T2) - READY (warn or doc only; the folder choice is the app's)
- No PR, branch, decision or debt names it. Nearest: #3690, #3501, #3503 merged (start_session audits). session-tiers:193 "taken from the working folder at start". Scan did not search "worktree" alone.
## record-writer agents and relayed owner words (T2) - OWNER'S CALL for the brief-marking half; page route exists
- Ruling: relayed-grant-read-from-page:1 "A relayed grant counts only when the receiver reads it from the page"; :49 "Auto mode trusts only words typed in the session's own chat. A relay is text another session wrote." The gripe's fix (briefs mark relayed words valid) reverses it.
- Route that exists: #1258 merged (receiver reads a relayed grant from the page), #3308 merged (routed closed item counts), merges via #2249, #3510, #1433 merged and auto-mode-owner-acts:26. Tried and dropped: #3038 closed unmerged ("A relayed grant carries the owner's exact words; the sender's guard checks them"). Branches lane/owner-word-relay(-b2,-r2,-rec2), relayed-grant-allow, archive/handoff-page-wakes-and-relays.
- Debts: ready-merge-relayed-yes-refused:3, routed-no-done-report-silent:7.
- Owner question to write (me): keep the page-only route for non-merge grants, or allow a quoted relay with time and source (what #3038 tried)?
## Session folder moves with no act (T2) - READY to investigate (cause unknown; no prior work)
- No PR, branch or record names the move. Nearest: #3438, #1240, #53, #3761, #3694 merged (sweeps, session_start pointer checks).
- Records: debt session-home-lane-visit:3,6; an-agent-outside-its-home-tree-must-stop:50-51 (session-home record ties cwd to a tree; no line says it moves the cwd). Related T1 gripe "Worktree removed while its lane ran" (not searched).
## Skill `ios-apps` one-build rule read as Mac-wide (T2) - OWNER'S CALL, joins the parked compile-gate entry (question 2)
- claude-settings#1151 merged draft "ios-apps: one home for the Mac-wide build, simulator and disk rules"; #3090 closed unmerged draft "one build per session, another session's build does not block yours" (the gripe's fix, tried and dropped). degen#347 merged "one Xcode build or test per session, no CPU or memory gate"; degen#275 merged.
- Degen debt one-xcode-build-no-check:3,7 (two lanes can start xcodebuild together; retire by a guard on xcodebuild). sim-lease-tool:5 is simulators only.
- Same question as the parked compile-gate entry's question 2 (cap compiles Mac-wide vs per agent): add a line there, no new entry.
## Tools differ by account or session, and the skill and hook assume `ArtifactData` (T2) - READY, partly done
- Done: claude-settings#3752 merged "Inbox counts claude-artifacts read-backs"; #2608 merged (cloud page tools allowed).
- Tried, closed unmerged: #2549 "Guards fire on the Mac artifact tool names (mcp__claude-artifacts__*)", #2927 "Artifact guards 5/5: read Mac artifact calls in the feedback guard and page note", #3124 (page writer by triage tag).
- Records naming ArtifactData only: question-reviewer-agent-hook:7, relayed-grant-read-from-page:73, page-check-at-export:18; home notes:120 artifact-hook-matcher-names (unverified). No branches.
## octopus-push (T3) - SOLVED for the main case; residue READY
- Main case (a merge origin already holds counted as new): octopus-push-refused:9 "a hit is re-read after one fetch; a merge the pushed remote already holds is not new"; #3566 merged "Test the octopus-push guard on a merge the remote already holds"; #2366 merged (the guard), #3707, #2339, #3760 merged.
- Residue: notes:199 (bare `git push` reads origin), :200 (chained pushes unread); the "override does not lift" part sits in its own bullet; octopus-push-refused:12 says typed override lifts it. Branches b-2242-octopus(-base), ta-2242-octopus(-base), archive/lane-pr-before-review-octopus.
## Owner's model word expires after one turn (T3) - OWNER'S CALL (departs from agent-model-cap:118)
- agent-model-cap:118: the floor passes "when the owner's last typed turn names Haiku (`owner_names_model` in hooks/guard.py)": one-turn reading is the ruled behaviour. start-session-not-pretooluse:26 same.
- PRs: #3688 merged "A model the owner names passes the floor"; #3805 merged; #2928 open draft "One override route, part 2" (a timed route may cover it). Branches lane/agent-model-cap-string-false-alarm(-tests), build/agent-model-cap-arm, test/agent-model-cap-scope.
- Owner question to write (me): keep last-turn only, or let a model word carry a time like `opus 2h` (e.g. `haiku 2h`)? Check #2928 first.
## Isolation check refuses ordinary commands as "too complex" (T3) - NOT CLAUDE-SETTINGS (harness check); workaround merged
- The "too complex" text is Claude Code's own worktree-isolation check, not in hooks/ (notes:1345); agent-powershell-tool:11 keeps it as is. Workaround merged: #1568 "Agents run a refused complex command as a written script", #1577 "Read-only agents split a too-complex command too". notes:1680: the split sentence is copied into 8 agent files (one-home debt).
- Unrelated hits: #3597, #3767 (fg-bash-while-bg). No branches.
- Suggest: move to T5 as harness; residue is the 8-copy sentence.

## T3-T4 scan, batch 3 (2026-11-23)
### brief-destructive-git guard refuses a brief that only quotes git commands (T3) - READY
- PRs: #2201 merged draft (the guard: refuse a spawn brief that orders a working-tree discard), #1754, #2390, #2287 merged (false-alarm fixes, none for quoted text); #2886, #2407 closed unmerged. Branches brief-destructive-git-fix, -win, -win-red (each also archive/).
- Records: session-tiers:21; an-agent-outside-its-home-tree-must-stop:13. No debt. Same family as the shared-tree quoted-text gripe (P9).
### Load brake blocks disk recovery (T3) - READY (rule exists; the brake breaks it)
- Rule: recovery-independent-of-state:29 (rule verification-recovery-independent-of-state); bare-merge-asks:13; lanes-run-no-full-ci-job:19 "free space first"; machine-load-brake:19 (orchestrator never braked on its own shell except a background lint start: an agent is).
- PRs: #3722 merged "compaction audit lets a disk cleanup call through while disk is full" (same idea, other guard); #3720, #3677 merged; #60 closed unmerged; #2977, #642 closed unmerged drafts. No branch on recovery. Fix: let a delete that frees disk pass the brake at a full disk, as #3722 did for the audit.
### other-checkout guard blocks work in a worktree the caller or its own agent made (T3) - OWNER'S CALL (widens an owner-ruled refusal)
- Ruling: an-agent-outside-its-home-tree-must-stop:17 (owner 2026-11-01: refuse a cd into another checkout, every repo); :32-33 (write refused into a linked worktree other than cwd's; remedy EnterWorktree or git -C); exemptions only :35 (caller's own old red-run folder) and :36 (linked checkout in the session's own scratchpad, top-level only) (false: see decision an-agent-outside-its-home-tree-must-stop, lines 34-35 give three cd exemptions: agent home, session home and the red-run folder). The gripe's fix adds "a tree the caller or its agent made", a new exemption.
- PRs: #3706 merged 11-21 09:11 CST (per-segment cd; installed state at the 21:35 banchi refusal unknown), #1066, #588, #2323, #1068 merged; degen#928 merged (the .build cache case). Branches other-checkout-read, -cp-own, -wrapper-env, -heredoc-text, dash-c-other-checkout-build, archive/other-checkout-cd-gap-cdac7db.
### self-role-claim (T3) - READY (heredoc false alarm; joins debt self-role-claim-false-alarms)
- Debt self-role-claim-false-alarms:3 lists two reads and a no-effect assignment, not the heredoc case; notes:1884 self-role-nospace-forms. Rule: session-tiers:192, :194.
- PRs: #3709 open draft (role launcher read passes the guard) is the nearest work in flight; #3389, #878, #3700 merged. No branch.
### Typed owner override does not lift (agent-role-model, shared-tree, other-checkout, octopus-push) (T3) - READY (text fix); the no-lift part is ruled for some rules
- Ruled no-lift: an-agent-outside-its-home-tree-must-stop:27 "No override lifts it" (but :44 "An owner override lifts it", another case); pointer-edit:23 (`never_lifted` reads `is_frozen`); agent-model-cap:128 (no override lifts the no-model refusal); :66 the spawn judge is liftable. protected-path:16 one refusal per override.
- So the fix that stays inside the rulings: a refusal in `never_lifted` must not print "type `override`" (same family as the next two queue gripes). Lifting those rules would reverse rulings.
- PRs: #1463, #2612, #3755 merged; #3074, #1382 closed unmerged; #2928 open draft. Branches archive/owner-override-one-route, owner-override-opus-route, override-strips-status-block, wbcr-override.
### Past-ruling stop guard vs the "type override" refusal (T3) - CLOSE WITHOUT A BUILD (the Stop guard worked)
- The gripe's own text: the push needed no override and no pre-tool refusal fired; the session asked the owner anyway, and the Stop guard caught it with ruling own-goal-dont-wait-on-me (questions-go-to-owner:22; guard-remedy-not-to-owner:144). No disagreement between two live refusals: one never fired.
- PRs: #679 merged (a refusal offers the override line), #1812, #583, #2612 merged; #2928 open draft; #3006 closed unmerged. Branches archive/past-ruling-timeout, past-ruling-on-send.
### "Type `override`" on refusals that block nothing (T3) - READY (text fix; same family as "Typed owner override does not lift")
- Guards named: silent-write (#3807 merged, no record names it), rm-after-cd (rm-after-cd-names-absolute-path:5; #688 merged), conflict-markers (commit-refuses-conflict-markers:5; #1402, #1508 merged). protected-path:16 one override lifts one refusal. #2928 open draft (one override route). Branches commit-refuses-conflict-markers, owner-override-one-route, override-strips-status-block(-2), lane/override-notes-pr, wbcr-override.
### records-page-ready guard remedy exits 0 without installing, so it cannot clear the refusal (T3) - READY
- The gripe's PR 1127 is banchi#1127 (merged 2026-11-23 03:47Z), not claude-settings#1127.
- Records: merge-reinstalls-from-main:10 (afterMerge runs merge/install_from_main.sh); stale-install-cost:9; ready-mcp-mark-guard:12 (records-page-ready reads the same head first); auto-mode-owner-acts:223; debt refresh-no-main-fallback:5 (a failed fetch warns, then the install goes on: likely the exit-0 path).
- PRs: #3756, #3396, #2819, #3796 merged; #2779 closed unmerged draft (reads the PR's repo). Branches records-page-before-ready(-2,-3), records-page-ready-reads-pr-repo, records-page-guard-derived-rows, records-page-stacked-build/-tests (+archive/).
### Spawn judge gives the same audit Explore brief different verdicts (T4) - READY
- Rule: agent-model-cap:103 (judge refuses an audit Explore brief that asks it to audit, review, judge, rate...), :66 (judge is claude-sonnet-5-5 via decision_watch.invoke_model: a model call, so verdicts can vary); haiku-prompt-hooks:11, :13 (hooks/call_judge.py).
- PRs: #544, #960, #957, #1033, #3748 merged; #2944 closed unmerged. Branch judge-replay-corpus (unread) may be a replay test for verdict drift. No debt names the drift.
### Agent worktrees pile up (T3) - READY, partly eased
- Eased since 11-20: degen#928 merged 2026-11-23 (clean_idle_builds.py clears idle trees' build output; degen debt idle-builds-no-check:3,7 wants it run by a hook under 35 GiB); claude-settings#3685 merged 11-20 (never reap a branch a live session checks out), #2783, #1071 merged; #718 closed unmerged.
- Records: when-a-worktree-may-be-removed:54 (SubagentStop reaper removes a finished agent's tree idle 30 min), :93; build-dirs-reaped-at-agent-end:8. The gripe's causes (15 s budget, alphabetical walk, 200-row payload cap) have no PR or debt found. Disk at 12:07 CST: 178 GiB free.

## T4 scan, batch 4 (2026-11-23)

### Session-board question box counts one-time check-ins as running tasks (T4) - READY
- Rule: session-board-mod-limits:48 counts a background command or workflow, not a monitor; names no one-time check-in. ci-wait-reads-run-status:37 defines a check-in (send_later, create_trigger, CronCreate, ScheduleWakeup); rule outcomes-mechanize-rules says a one-time check-in is not tracking. :52 Routines not covered. Fix stays inside the rulings: the box count skips check-ins.
- PRs: #665, #648, #667, #652 merged (no box while work runs); #3236 closed unmerged. Branches coordinator-session-board(-2), question-form-task-context.
### Spawn judge reads a subagent's tidy of the consultant's own owner-questions file as the waiting page (T4) - READY
- No PR, branch or debt on the misread. Same class seen here 12:09 CST 2026-11-23: the judge refused a Sonnet writer brief that appended to claude-settings-gripes-owner-decisions.md, calling it a waiting-page item (questions-go-to-owner).
- Records: haiku-prompt-hooks:13, agent-model-cap:66 (hooks/call_judge.py); decisions-reach-a-clickable-pick:7 and page-stale-publish:5 define the page (the repo's page, skills/waiting-page/page.html), not a local file.
- PRs: #876, #636, #960, #1055, #648 merged; #2944 closed unmerged.
### Red-run commit guard reads paths inside a sed pattern as added test files (T4) - READY (fix tried twice, never merged)
- PRs: #1947 closed unmerged draft "Read a sed script as text, not as a file path, in the builder test-path check" (the fix); #2831 closed unmerged (frozen-path reads sed operands); #1691 closed unmerged; #3807, #3747 merged; #3774 open draft. Branches sed-script-not-a-path, sed-script-not-target, sed-operand-reader, red-run-bad-line.
- Rulings: red-run-trailer-on-test-commits:33 (a `sed -i` onto a test path counts as adding it: only the operand, not the script), :7, :16; builders-cannot-edit-tests:94. Rule building-scanner-respects-strings applies.
### Feedback-inbox Stop check reads the session's own check-ins as owner messages (T4) - READY (gap already noted)
- notes:392 names it: "a scheduled, PR-activity or relayed prompt with no ... tag counts as an owner message toward a burst"; :394 (burst rule). Rules: owner-feedback-inbox:73 (four Stop cases), ci-wait-reads-run-status:37 (defines a check-in), inbox-saves-other-notices:7.
- PRs: #3318, #3752, #3063, #903 merged (other skips: Grant line, artifact read-backs, subagent hand-back); #3076 closed unmerged (skip echoes of owner-run commands); #3410 closed unmerged. No branch on this skip.
### `shared-tree` guard reads quoted text as a worktree removal (T4) - READY (rulings already say quoted text is text)
- Rulings on side of the fix: bare-merge-asks:10 "Quoted text, heredoc bodies and comments ... are text"; an-agent-outside-its-home-tree-must-stop:33 (a cd in a quote is text); guard-that-cries-wolf-is-spent:7. The removal rule itself: when-a-worktree-may-be-removed:26, an-agent-outside-its-home-tree-must-stop:40.
- PRs: #3706, #1076, #330, #2375 merged (same fix for other guards); #1820, #2508 closed unmerged; #3800 open draft (git reset, not this). Branches cull-shared-tree, heredoc-text-guards, heredoc-keep-gap-cases, claude/heredoc-quote-leak. Same family as brief-destructive-git (batch 3).
### parallelism-no-mid-task-talk (T4) - OWNER'S CALL (the owner called the rule "overly delicate"; loosening it changes a CLAUDE.md rule)
- The judge: haiku-prompt-hooks:14 (SendMessage wording judge judges the rule by wording alone), :42 (busy path timing unpinned); questions-go-to-owner:27 (both judges in hooks/sendmessage_state.py treat every receiver as a peer); session-messages:102 (can refuse news to a busy peer); owner-override:16 (an override lifts both judges).
- PRs: #645, #3099, #2261 merged; #3206, #1805 closed unmerged; #2928 open draft. Branch peer-wake-starts-window.
- Owner question to write (me): narrow the judge (refuse only a message that changes a running peer's task) or loosen the rule text, or keep.
### Merge tool's silent-undo check calls a superset rewrite a drop (T4) - READY (debt exists; escape line exists)
- Debt inplace-edit-under-0-9-flagged:3,5 names it (a line main only added needs 0.9 similarity); two-agent-merge-silent-undo:3. Escape today: `Drops-lines: <path> -- <reason>` (silent-undo-check-design:23).
- PRs: claude-settings#3401 merged (appended negation is no drop); #3387, #2059 closed unmerged; the gripe's own banchi#1128, #1129 merged. Branches silent-undo-appended-negation, silent-undo-checks-pr-base, silent-undo-merged-main, silent-undo-reads-pr-body, and more.
### roadmap-one-writer (line 116 bullet) (T4) - IN WORK as a debt (awaits its measurement)
- Debt local-triage-tier-proof:9 "The code is built... stays open until the measurement below." #3389 merged (role from a launcher-set role file); #1254, #1095 merged; #1141, #1378 closed unmerged; home#565 merged. Rules: session-tiers:44, :192-193; runner-state-on-record:12.
- Branches lane/roadmap-one-writer (+archive), debt/local-triage-tier-proof, handoff/local-triage-tier-proof, local-triage-tier-proof, local-triage-tier-build.
- Ties to Degen's 12:07 gripe (no `cs-build:triage` tag; coordinator cannot set it).
### Feedback inbox hook demands items for non-messages (T4) - PARTLY SOLVED; residue READY (debt open)
- Solved parts: #3701 merged 2026-11-20 (bash-input echoes and bare pastes), #903 merged (subagent hand-backs), #940 merged (peer-session frames, a bandaid), #3752 merged (artifact read-backs). Ruling owner-feedback-inbox:30-34 (bash-input-only not saved; paste-only saved; MACHINE_TAGS never captured).
- Residue: debt inbox-saves-other-notices:3 "Still open" (teammate-message, webhook-payload, wake not skipped), :5. #3076, #3691 closed unmerged.

## T4 scan, batch 5 (2026-11-23)
### Refusal costs on one-line changes (T4) - IN WORK as a scheduled judgment (notes:408, due 2026-11-25)
- notes:408 guard-denies-unjudged: whether silent-write (git -q) earns its refusals is unjudged until 2026-11-25 (the cull test). notes:1143 silent-write-ref-gaps "Widen only after an incident"; debt silent-write-gh-repo-flag-first:1. commit-refuses-conflict-markers:12 (commit then push in one call refused; push in its own call).
- PRs: #3807, #263, #1508, #1593, #1402 merged; #446 closed unmerged. Branches commit-refuses-conflict-markers (+merge-notes/). This gripe is evidence for the 11-25 judgment: pass it to that cull.
### roadmap-one-writer misreads a variable path (T4) - LIKELY SOLVED by claude-settings#3694 (merged 2026-11-20 20:03Z, "Read a push folder assigned earlier in the same command"); body unread, confirm
- Earlier tries: #2032 closed unmerged ("read the push's folder from the caller's segments; an unread folder asks"); #2526, #1095, #3245 merged. Debts nearby: notes:1773 push-wrapped-cd-denies, :1952 guard-merge-families-miss-push-delete (both `_push_calls` in hooks/guard_merge.py).
### Red-run guard may flag a pushed commit (T4) - READY to verify (unconfirmed; one read settles it)
- red-run-trailer-on-test-commits:16: the push check reads "the range the conflict-markers push check reads"; no line says commits already on origin are skipped. octopus-push fixed the same question for its own read (#3566 merged; octopus-push-refused:9). Refusal text at hooks/guard_merge.py:779-839; the gripe's cite :883 unread.
- PRs: #3747, #3707 merged; degen#646 merged (the gripe's case). Debts: notes:200 octopus-push-chain-unread (same range read); degen notes:448. Branches archive/red-run-pre-push, red-run-mutant.
### builder-test-edit (T4) - CLOSE WITHOUT A BUILD (rules cover it: a test-author edits test comments); the "loosening would reverse a ruling" claim is false (see decision builders-cannot-edit-tests: a builder may rename tests and edit comments and docstrings, owner 2026-11-18 15:50 CST)
- Ruling: red-run-trailer-on-test-commits:32 "a builder never edits them, a test-author writes them"; builders-cannot-edit-tests (guard #227, #1073 merged); #3676 merged (red cases for rename, comment and docstring edits: comment edits are refused on purpose is false, see decision builders-cannot-edit-tests: rename, comment and docstring edits are allowed, owner 2026-11-18 15:50 CST; red-run-trailer-on-test-commits:32 covers only the three mutation tests). Degen's own debts already route it right: degen notes:407, send-answer-test-doc-stale:7 ("a test-author lane rewrites the header line").
- The gripe's fix was tried and dropped: #3082 closed unmerged ("A builder may change only comments in a test file", step builder-test-comment-edit); #2239 closed unmerged.
### Test-author role refused a docs/map edit that map-check demands (T4) - READY
- Map rules: map-lists-record-named:17 (a tracked file a record names needs a map line), map-tested-by-line:9, map-facts-are-checked:19 (MAP9 in skills/plain-english-map/scripts/map-check.mjs); test-temp-standard:23 (role home agents/test-author.md). notes:888 map-path-hard-coded.
- PRs: #1270 (map tested-by line), #1291 (test-author owns a CI step that runs tests: same kind of role widening), #2538, #908, #3776 merged; #3673 open draft. No branch on test-author plus map. Fix: let a test-author write the map line its new test file needs, as #1291 did for CI steps.
### Drops-lines remedy collides with `cite-by-id` and the body-file reader (T4) - PARTLY SOLVED (commit trailer); residue READY (PR body / body-file)
- Solved for commits: #361 merged "a commit's Drops-lines trailer may name its record path"; agents-get-standing-rules:13 (no record path in a commit message except the Drops-lines trailer). #672 merged (reads Drops-lines above the posting footer), #426, #3545, #235 merged.
- Residue: cite-by-id-refuses-unread-file:1, lane-by-slug:11 (refuses a message file the guard cannot read: the body-file path); rulings-declare-kind:23. #1940 closed unmerged (body-file cleanup and name). No branch. Escape form: silent-undo-check-design:23.
### `ready-mcp-mark-guard` does not count the `make merge` form (T4) - READY
- No record or PR names the `make merge` form. Guard: ready-mcp-mark-guard:5, :23 (family in hooks/test_guard.py). Prior: #3765, #3756, #3784, #3766, #3500 merged; #3018 closed unmerged. notes:1143 (silent-write already reads `make merge`: one reader to share). banchi D042:96, D171:7 name `make merge` as a verb. Branch mcp-merge-unguarded (nearest).
- Same guard as Degen's 12:07 gripe (no draft run on a link-only PR).
### No foreground-wait guard (T4) - SOLVED by claude-settings#3686 (merged, "Refuse a long foreground wait-until"); 25 s threshold unchecked
- Also #3597 merged (refuse long foreground commands while background work runs), #1797, #3558 merged. Rules: stall-watch:8, :29, :54. Branches archive/lane-lint-foreground-guard, waiter-monitor-allowed.
### No allowed way to wait for a peer agent's push (T4) - READY
- No record covers a bounded wait on a peer's remote ref. Allowed waits today: wait-until in the background (#1797, agents-wait-with-monitor:13), wait-pid for a pid this session started (#907), one short pause (#373), Monitor (agents-wait-with-monitor). #3686, #3558, #452 merged. notes:1948 (RV.wait_for unbounded by owner ruling P5). Branches peer-wake-starts-window, ci-wait-subscribes-first, lane/push-branch-held-elsewhere. Fix: a Monitor until-loop on `git ls-remote` may already be allowed (unverified); else add wait-ref like wait-pid.
### Refusal after a rebase does not point to the sanctioned push (T4) - IN WORK: open draft claude-settings#3580 ("Force-push guard: remedy names the sha lease form", replaces #2724); an owner decision is already pending in notes:523
- notes:523 stale-safe-force-push-sha-lease "Fix: none — owner decides. Until: 2026-11-26". notes:1273 (a rebase of a pushed lane branch goes to a new branch name, never a force push), :1802, :1351. Rule stale-safe-force-push:15-17.
- Earlier: #2724, #1967 closed unmerged; #240, #1255, #1429 merged.

## T4 scan, batch 6 (2026-11-23)
### Pick guard misses a question sent to the page writer (T4) - READY (cloud half fixed; local SendMessage half open)
- Cloud fixes merged: #3093, #2489 (pick guard learns the page writer in a cloud session), #3763 (accepts a session_inactive send), #3632 (page-writer key). #2870 closed unmerged (a coordinator pick must reach the waiting page). The gripe's cite: report_guard.py:1498-1503 counts only a cloud "delivered" body. No record names the pick guard (claims-carry-backing:17, refusals-reach-the-owner:12 name report_guard).
- Branches pick-reaches-page (+archive), pick-claims-match-page, lane/step-pick-claims-match-page, pick-ack-past-ruling, claude/coord-pick-needs-record, worktree-page-writer-key-follows-tag.
### Pick guard (T4) - READY (the two-account half joins "One page in two accounts")
- The guard named `home-triage` though no such session runs, and read only the `waiting-page` key whose page lives in the other account. Records: waiting-data-in-repo:11 (`waiting_page(root, account)` reads that account's link, else the first), :27; session-tiers:66, :70. Debt live-pages-first-link-only (batch 1/2 facts). PRs #3763, #3760, #3093, #2489, #3571 merged; #2870 closed unmerged. No open PR or branch.
### Pick guard fires only at Stop (T4) - READY (brief-text half); the "check before shown" half may not be buildable
- Rules: decisions-reach-a-clickable-pick:11 (every question goes to the page writer in the same turn); guard-remedy-not-to-owner:101, :109; question-form:37 (same check on a Stop whose reply holds Input Needed). parallelism-keep-going already says an undoable follow-up needs no ask: a brief line can cite it.
- A reply's text has no hook before it shows (the question box does: question-form); unverified. PRs as for Pick guard. Branches past-ruling-owner-only, archive/stop-blocks-live-tasks.
### Report, inbox, handoff and compaction Stop guards refuse one gap per round (T4) - READY (fix tried once: #2836 "Stop checks speak in one merged message", closed unmerged)
- Branches stop-checks-one-message (+archive), stop-checks-departs-fix(-r2,-r3), stop-checks-draft-carry(-r2,-r3). Rules: precompact-handoff:26 (handoff-unread), :48 (compaction-audit); owner-feedback-inbox:139. Debts start-session-checks-after:3, inbox-send-window-unbounded:3. Merged: #3362, #3062, #994, #986 (the guards themselves); #3006 closed unmerged.
- Seen here 12:06 CST: handoff-unread then compaction-audit refused one after the other, one per call.
### Past-ruling guard and `parallelism-keep-going` give opposite orders on work in another repo (T4) - READY (the rules agree; the guard misapplies one)
- Rule parallelism-keep-going asks first for "work in a repo other than the one the session started in"; questions-go-to-owner:7 lists that exception; :22 cites own-goal-dont-wait-on-me (owner 20:18 CST 2026-11-14: do not wait on the owner for an undoable act), whose full text is in no record. The past-ruling guard (question-form:37; guard-remedy-not-to-owner:144) applied own-goal to cross-repo work. Fix: the past-ruling check skips own-goal when the ask is for another repo; and give own-goal's text a record home.
- PRs: #670, #643, #622, #3099, #1016, #3763 merged. Branches archive/past-ruling-timeout, carry/past-ruling-s1-block, past-ruling-on-send.
### Report-shape guard fires on a turn that landed nothing (T4) - READY to verify (records disagree with the gripe)
- notes:516 report-on-empty-turn-unchecked: "The report guard returns early when nothing landed" (Until 2026-11-19, passed, not culled); guard-remedy-not-to-owner:25 (landed turns only); claude-md-shrink:18 (rule reports-no-report-when-nothing-landed is unmechanized). So either the guard's "landed" read misfired (e.g. counted a non-landing write) or it was another check. One read of the refusal and the turn settles it.
- PRs: #10, #119 merged; #2527 closed unmerged. No branch.
### A push to a ready PR leaves its records page stale, and the remedy restarts CI (T4) - LIKELY SOLVED by claude-settings#3598 (merged, "Merge tool heals a stale records page under none"); confirm the heal does not restart CI
- merge-practices:15 "a stale records page is healed inside the confirm"; ready-mcp-mark-guard:17; draft-until-reviewed:26. Also #2542, #1035, #2512 merged; #3019, #3346 closed unmerged. Branches records-page-before-ready(-2,+archive -3), ready-remedy-names-ready, pr-ready-guard.
- The gripe's cite "mailaudit PR 390" is a different subject (REST title "Hand: end-of-day pile and Not normal today"): the cite looks wrong.
### `lane-start` topic check takes one word, the helper takes more (T4) - READY
- Guard lane-one-topic: #1136 merged; session-tiers:74, :212 (compares the two written slugs), :214; brief-ids-in-roster:40 (reads line one only). #3168, #3549, #2250 merged; #1523, #3111 closed unmerged. Branches lane-start-checks-open-pr, lane-start-overlap-check, lane-start-tags-cs-step. Degen debt new-lane-no-check:1.
- The helper's longer-topic claim (~/.claude/bin/lane-start) unverified. Fix: one topic reader shared by guard and helper (rule building-one-home-per-capability).
### Merge tool has no batch proof mode (T4) - OWNER'S CALL (batching was removed on purpose)
- #3049 merged "R42 act 4: per-lane merge, remove batching"; session-tiers:101 "Main's merge tool has no `--batch-build` or `--batch-drop`." standing-merge-grant:55 and rule git-integration-branch-merge allow one PR to combine several reviewed lanes, so a combined PR is the sanctioned batch. #1788 (merge --build-batch), #3004 closed unmerged. #3746 merged (merge on the first proof). degen#549, #678 merged (CI once per batch, reuse a green PR run). notes:1258 (does a branch run count as milestone proof, until 2026-11-25).
- Owner question to write (me): keep per-lane merges plus combined PRs, or bring back a batch proof step in the merge tool (reverses R42 act 4)?
### Janitor sweep `--confirm` fails to delete a merged branch and gives no reason (T4) - READY
- Likely rule behind the skip: merge-deletes-batch-lanes:16 (a local branch is deleted only when its tip is an ancestor of the merged head; a squash merge leaves it not an ancestor), and #3685 merged (never reap a branch a live session checks out). The sweep prints no reason: the fix is a reason line per skip. sweep-shuts-down-idle-simulators:5 (home janitor/sweep.py).
- PRs: #3670, #302, #81, #2952 merged; banchi#579 merged. No open PR; no debt. Branches archive/sweep-fast, sweep-lock-age, stale-cites-janitor-skills(-2).

## T4 scan, batch 7 (2026-11-23)
### Janitor sweep keeps an unregistered stray under `.claude/worktrees` forever (T4) - READY (cause read from the rule)
- the-janitor-is-one-machine-wide-sweep:9 "runs `git worktree prune -n -v`, acts only on what that names": an unregistered folder is never named, so it stays. :5 (removes a spent worktree). an-agent-outside-its-home-tree-must-stop:40 (hand removal refused; the sweep is the tool). No janitor code uses `hash-object` (the gripe's proof idea).
- PRs: #3708, #3696 merged (leftover-temp sweep tier: the nearest home for this); #1977, #588 merged; #3724 closed unmerged; banchi#943 merged. No branch.
### Worktree-create lock times out under load (T4) - NOT CLAUDE-SETTINGS (Banchi's own lock)
- The lock is banchi's: banchi#1033 merged ("Serialize worktree creation with a lock"), #1041, #1040, #805, #802 merged. Banchi debts notes:44-46 name its gaps (takeover put-back, reused pid reads live so a waiter sits to the wait limit, re-entry list outside the lock). No claude-settings record or PR. Route: Banchi's own lane (flag to Banchi).
### `sim-test --help` boots the Duo and takes the sim lock (T4) - READY (confirmed still open by a read, 12:29 CST)
- ~/.claude/bin/sim-test:92-99: the argument loop has no --help or -h case; `*) break` passes it on as an xcodebuild argument, so the lock, lease and boot path runs. usage() exists at :83. Fix: a `-h|--help) usage ...` case with exit 0, before the lock.
- PRs: #1145, #1022, #1202, #653 merged; degen#288, #329 merged. Rules sim-lease-tool:10 (lease on the own-boot path, before simctl boot), sweep-shuts-down-idle-simulators:7, :16. Branches sim-lease-load-brake, sim-tool-lease-fix, claude/sim-lease-fixes, tests/sim-test-boot-frame-check.
### sim-lease blocks the Duo while the Pro slot is held (T4) - SOLVED by claude-settings#3689 (merged 2026-11-21, "sim-lease grants the Duo beside the Pro"); move to T5
- sim-lease-tool:9 "A held Duo or Pro never refuses the other device; only the load brake limits a grant"; :7 (owner ruling sims-load-brake-only, 2026-11-12 21:59 CST); sim-test-is-the-one-boot-path:27. Residue: debt sim-boot-cap-outlives-ruling:5 (a 2-device cap left in place). #3081, #2787, #3482 closed unmerged; degen#470, #457 merged.
### sim-lease cannot take a chosen Duo slot (T4) - READY (adds a flag; departs from nothing ruled)
- sim-lease-tool:8 (usage has no --slot), :9 (Duo takes slot 1, slot 2 only while slot 1 is held and 5-min load < 60); sim-test-is-the-one-boot-path:27. Debt sim-reuse-takes-no-lease:3 (reuse path takes no lease). #3689, #1202 merged; #2787, #3482, #1599, #1709 closed unmerged. Branches pro-slot-udid(-v2,+archive), carry-sim-lease-gaps, sim-lease-gaps-fresh, sim-lease-gaps-tests-2.
- Seen by Sim Manager 2026-11-22: told Home the wrong slot order; a `--slot 2` would let a session take Duo 2 while Duo 1 is free.
### Merge tool idle-lanes warning (T4) - IN WORK: open drafts claude-settings#3702 (stale live file rebuilt or prints its age) and #3699 (stale live file fails a doing step)
- Rules: session-tiers:86 (after each landed merge the tool prints the lane list), :89 (a stale or unreadable live file prints unknown), :92 (owed line names `merge --idle-lanes`). notes:2149 idle-lanes-reads-closed-lane-item. #3108, #3365, #3253 closed unmerged. home#735 merged (Home merges with no CI). Branches lane/merge-runs-idle-lanes, idle-lane-archive-at-merge.
### `stall_watch` needs a second check-in after a draft/ready toggle (T4) - READY
- ci-wait-reads-run-status:37 "The check keeps one wait, opened by the newest ready call": a toggle opens a new wait, so the old check-in no longer counts; :36 (never past 55 min); ci-wait-cap-guard:19. #3063, #3558, #3779, #3766 merged. Branches ci-wait-stop-checkin-v2 (+archive), ci-wait-subscribes-first, ci-wait-cap-55 family. Fix: a toggle carries the open check-in to the new wait. Gripe's PR 1126 likely banchi#1126 (merged, "Walk plan: never drop an owed copy").
### `cheap-lints` reads "unknown" when no checks are configured (T4) - READY (ruling already says what to print)
- lanes-run-no-full-ci-job:50: a repo with no list "prints one line saying so"; notes:2307 quotes that line ("this repo declares no ready checks (merge.readyChecks)"); notes:1530 (no test of its wording); ready-mcp-mark-guard:8; draft-until-reviewed:11 (FAIL or unknown keeps the PR a draft: so "unknown" here blocks). #3412, #3397, #3782 merged; #3420, #1591 closed unmerged. No branch.
### hand-made-worktree and git-env-set guards (T4) - READY (false-alarm debt exists)
- notes:86 git-env-set-false-alarms (safe forms refused); rule git-env-set-refused:5 (no agent command may set GIT_DIR, GIT_WORK_TREE or GIT_INDEX_FILE); session-tiers:45 (record-branch push); an-agent-outside-its-home-tree-must-stop:40. #588, #2388, #2494, #1095, #3640 merged; #1832 closed unmerged. Branches lane/two-worktrees-t3, lane/branch-force-worktree, roadmap-ref-fresh.

## T4-T5 scan, batch 8 (2026-11-23)
### Merge tool prose judge (T4) - READY (fix tried twice, never merged)
- claims-carry-backing:68, :85, :86 ("Cap: 3 files per merge"; lines past it read UNKNOWN), :94. Tries closed unmerged: #1609 (pack lines into 3 parallel calls so every changed line is judged), #1883 (tell line-verdict calls they have no tools; name each unread line), #1810. Merged: #1408, #745 (claude-settings), home#745, home#746 (2026-11-21). Branches prose-judge-at-merge, prose-judge-exact-title-backed, judge-timeout-retries-once, docs-back-unbacked-claims.
### No shared tool retires remote branches (T4) - READY (the archive-then-delete rule exists; a tool does not)
- archive-then-delete-join:1 (a remote delete after its archive push runs only when `&&` joins it), :7 (six branches deleted with no archive copy); rule shared-trees-archive-then-delete. degen cloud-only-feasibility:27 (cloud git proxy refuses remote deletes: Mac or owner only). #3295, #616, #1744 merged (guards); #2310, #1796 closed unmerged; degen#323 merged. Many archive/* branches in six repos (counts capped).
### Designs inside large page HTML (T4) - LIKELY SOLVED by rule (mockup-home:5: a mockup named by a waiting item or step is a file in docs/design/); confirm Home follows it
- #1185 merged (a step's mockup must be a file on origin), #1159, #1158, #1154 merged; #3065 closed unmerged (splice --add-design); home#770 merged. waiting-data-in-repo:9, :24 (page mockups in designData, exported to waiting/page/designData.json). Home already points mockups at files (home duo-status-bar:35).
### Designers have no default push target (T4) - READY (two debts already name it)
- Debts: blind-brief-no-branch-slot:3 ("A blind designer then has no branch to push to"); notes:1248 designer-unpushed-worktree-lost ("No hook pushes for the designer"). Rules: builders-cannot-edit-tests:57 (designer: at commit, push and stop); plain-push-asks:17, :47 (worktree-agent-* names refused; remedy `git push origin HEAD:<lane-branch>`). #2467, #2465, #1833, #625 merged; #1896, #1143 closed unmerged. Banchi has 14 design-mock/* branches (the target used by hand). Fix: briefs name a `design-mock/<slug>` branch by default.
### start_session (line 168 bullet, T4) - NOT CLAUDE-SETTINGS (the desktop app refuses a start on a turn another session's message began)
- The refusal is the app's own rule (a turn started by a peer message or an automated event cannot start a session; the app's session-start guidance says so). No claude-settings PR, branch or debt names it. Nearest: start-session-not-pretooluse:7 (app shows a start card for any PreToolUse hook on start_session); #3501, #3690, #3503 merged; #3381, #2894, #2572 closed unmerged. Workaround: propose the start (an own_initiative card) and let the owner start it.
### agent-model-floor refuses Haiku for a trivial agent (T5) - CLOSE WITHOUT A BUILD (ruled: Haiku runs only in Explore; an owner-named model passes)
- agent-model-cap:10 "Haiku runs only in Explore"; #3688 merged (a model the owner names passes the floor); start-session-not-pretooluse:24, :26 (for start_session the floor is no longer a pre-start refusal). #1037, #3503, #2292 merged; #3381 closed unmerged. Changing it is the owner's call (ties to "Owner's model word expires", already an owner entry).
### Unstarted work held behind unrelated work (T5) - SOLVED by claude-settings#3684 (its own bullet says "already fixed": lint/report_guard.py refuses an Unstarted wait on a PR with no shared file, 6ad33e9de). No scan run: the bullet carries its fix. Related: the spawner-waiting gripe (READY) extends the same check.
### Time guard (T5) - READY (small: skip a time inside a quote of a peer's words)
- It flagged "02:50Z" inside a peer's quoted UTC stamp. Rule style-time-central-24h; guard-remedy-not-to-owner:185, :187; rewrite-cite-predates-ruling:14 (stamp zones CST, CDT, UTC, GMT). #3609 merged (the guard), #1104, #974 merged; #2720 closed unmerged. Branch lane/refusal-names-now-central. No debt. Same family as the quoted-text false alarms (shared-tree, brief-destructive-git).
### CI-wait notices fire in a repo with CI off (T5) - PARTLY SOLVED; residue READY
- Solved for a repo with no workflow: claude-settings#3679 merged 2026-11-19 ("CI wait: a repo with no workflow opens no wait"). The gripe's ios-adblock hits came after it: ios-adblock#177 (merged) kept workflows as manual-only, so a workflow file exists and the wait still opens. Residue: a repo whose merge config says requiredChecks none (#3624 merged reads that) or whose workflows are dispatch-only opens no wait.
- #3590, #3779 merged; degen#765 merged. Rules private-repos-no-ci:3, ci-wait-reads-run-status:36; debt ci-wake-cloud-unproven:3. Branches ci-wait-cap-55 family, no-ci-starter, lanes-no-ci-record-claims.
### Process-args guard refused `ps -o command` (T5) - CLOSE WITHOUT A BUILD (ruled guard; allowed forms exist)
- process-args-guard:5 (refuses printing other processes' full arguments), :13 (allowed: `ps -o pid,comm`, `ps -p <pid> -o comm=`, `ps -o ppid= -p <pid>`); PR 2490 merged 2026-11-10. Sim Manager used `ps -Ao pid,ppid,pcpu,comm` and `lsof -d cwd` without a refusal. Note: banchi D122:38 records a script comparing `ps -o command=` (inside a script, not an agent command).
## T4-T5 scan, batch 9 (2026-11-23)
### `ask-alone` misnames the act (T5) - READY (fix tried twice, never merged)
- #2918 and #2329 closed unmerged ("ask-alone: a plain chained git push is no forced push"); branches ask-alone-push-not-force-r2 (+archive, and archive/ask-alone-push-not-force). Rules ask-commands-run-alone:5; plain-push-asks:78, :92; refuse-git-after-missing-cd:21; auto-mode-owner-acts:158 (PUSH_REASON in hooks/guard_push_delete.py). #448, #435 merged; #1531 closed unmerged.
### Lane archive reminder (T5) - LIKELY SOLVED (merge --idle-lanes after each landed merge: #3667, #3142, #2816 merged; archiving scope #2848 merged; home#697 merged "archiving lanes needs no owner ask"); residue in work with the idle-lanes drafts (#3702, #3699)
- session-tiers:86, :92-94 (batch runner archives each PR lane after its merge; lane tag cs-archive-ready), :202. #3383, #3365 closed unmerged. Branches idle-lane-archive-at-merge, archive-list-at-merge(-b), lane/merge-runs-idle-lanes, and more.
### Mail reminder repeats every prompt (T5) - READY (no prior work on the repeat)
- The reminder comes from the UserPromptSubmit mail read in hooks/local_time.py (haiku-prompt-hooks:44). session-messages:25 (addresses). Mail PRs #3114, #2990, #2849, #2552 merged; #3215, #3137 closed unmerged. Branches mail-read-receipt(-red*), mail-guards-read-send-message, mailbox-all-messages, mail-wait-notes. Fix: remind once per new message, not per prompt.
### ios-ship passes a dead build number (T5) - READY (confirmed still open by a read, 12:37 CST)
- bin/ios-ship:257 still passes CURRENT_PROJECT_VERSION="$build" (live copy and checkout agree). degen#794 merged (build = commit count via scripts/app_version.sh), degen#799, #304 merged. claude-settings#571, #2493, #587 merged. Rule ios-ship-is-one-shared-tool:5, :27. Degen debt phone-ipa-inline-build:1. No branch. Fix: drop the timestamp or let the repo's version script own it.
### export_page.py check_designs (T5) - NOT CLAUDE-SETTINGS as a code fix (ruled fail-open); Home's setup: run the shared Playwright setup
- page-item-design:22: with no Playwright or Chromium the check allows and logs one noted line (fails open, by design); :8; render-browser-no-keychain:11; shoot-is-one-shared-command:20. Shared setup exists: #644 merged (one shared Playwright setup), #757, #333, #3799 merged; #2001 closed unmerged. Route: Home installs Playwright once (flag to Home).
### Owner ruling to file: box-served install first for every app (T5) - READY as a record (no scan: the bullet is an owner ruling waiting for its record in claude-settings, e.g. skill ios-apps or a decision record). Facts: its own bullet.

### Banchi's scheduled demo-mirror job ran nearly six hours at full CPU (T5) - NOT CLAUDE-SETTINGS (Banchi's own launchd job; no scan: Sim Manager traced it at 11:00 CST)
- scripts/demo-mirror-daily.py, Banchi decision D295; nine Python workers from 04:30 CST; gone by 11:09 CST. A claude-settings angle exists only if the load brake should read launchd jobs (machine-load-brake reads memory and disk only). Route: Banchi.
### Skill `ios-apps` testing standard incomplete (T5) - PARTLY SOLVED (prose half: #3086 merged 2026-11-13, test shape per kind of test; #3682 merged fold-state smoke); residue READY (starter code: #3092, #3087 closed unmerged; branches ios-apps-test-shapes-starter-2, worktree-ios-apps-test-shapes-starter)
- degen#675 open draft (Duo render tests at both Duo sizes) and degen#924 open draft are Degen's own. swift-tests-at-milestones:13 (home skills/ios-apps/SKILL.md); duo-fold-tool:14.
### Seven paused guard steps need a keep-or-drop ruling (T5) - SOLVED (all seven settled: three built, four dropped to notes)
- Built: #3705 merged 2026-11-19 (hold-zero-tests-fails), #3706 merged 2026-11-21 (shared-tree-guard-reads-last-cd), #3707 merged 2026-11-21 (silent-undo-reads-octopus).
- Dropped to notes: commit a0819327ed (2026-11-19, "File four goal debts and four dropped-step notes") files docs/notes for brief-ruling-has-source, lane-default-checks-rulings, review-model-from-agent-record, scratch-probe-cleanup (my read 12:41 CST).
- Next: close; the owner may revive any note (a note becomes a debt after a real incident).
### SendMessage has no read receipt (T5) - NOT CLAUDE-SETTINGS (desktop app feature)
- Tried in claude-settings: #3137 "mail status: a sender reads whether its message was taken" (draft, closed unmerged); branches mail-read-receipt, mail-read-receipt-red, -red2, -red3, archive/handoff-mail-read-receipt. session-messages:32 says remote mail differs from local SendMessage. degen: no hits.
- Next: app feature request; nothing to build here.
### Heavy lock dropped while a bulk job runs (T5) - NOT CLAUDE-SETTINGS (home and degen tools)
- Home debt notes.md:5 heavy-end-no-label (a stray --heavy-end clears another job's lock); degen debts notes.md:179 deploy-heavy-trap-order, :516 deploy-feed-copy-rm-skips-heavy-end, :457 cloud-heavy-lock-local. home#811 (open draft, --local mode) and home#675 (merged, box lock) touch the lock but not the non-child pid. claude-settings decision stall-watch:43 names wait-pid as the one allowed wait.
- Next: flag Home and Degen; the non-child pid hold is not filed as its own debt in either.
### Deploy check-in reply not enforced (T5) - NOT CLAUDE-SETTINGS (already a degen debt)
- degen debt ha-checkin-has-no-max-age.md:3-7: nothing in tools/deploy-degen reads the check-in; check option not chosen. degen#381 (merged) recorded the 5-min rule; degen#359 (merged) filed the debt.
- Next: tracked in degen; close here once Degen confirms.
### Banchi pre-commit hook prints a false `cd` error on `roadmap` commits (T5) - NOT CLAUDE-SETTINGS (Banchi step precommit-skips-records-branch)
- Still present: banchi origin/main scripts/githooks/pre-commit:126 runs `cd scripts/githooks` with no `-d` test (my read 12:40 CST). banchi#1125 (merged) fixed the revert guard on the record branch, not this hook.
- Next: flag Banchi; the step is open.

## agent-role-model (T2)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #957 merged/draft "Explore runs Sonnet only with an Audit: first-line"; #1033 merged/draft "Refuse any spawn above its role's model; Audit:"; #3074 closed/unmerged/draft "An owner override lifts the Explore model veto"
- Branches: origin/explore-veto-offer
- Main: docs/decisions/agent-model-cap.md:9, :13, :123, :281
- Export: subagents/agent-aefbd971f07dd2855.jsonl:48 "a refusal of a spawn above its role's row (agent-role-model"

## Workflow Explore agents ran on Sonnet, not Haiku, unseen (T2)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3814 merged "Test: a Workflow agent() with a row agentType and"; #1055 merged/draft "Judge Workflow agent() spawns by the role row and"
- Main: hooks/guard.py:4786, :4861, :4884 (Workflow agent() naming a role with a row and no model)
- Export: rule text only

## A Duo keeps the last user's text size and fixture builds (T2)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #1246 merged/draft "sim-test boots a Duo by default and can hold it"; #3482 closed/unmerged/draft "sim-lease, sim-test: a reuse takes a lease, two"; #3066 merged/draft "sim-test deletes the PosterBoard wallpaper store"
- Branches: origin/archive/carry-sim-lease-gaps
- Main: no text-size reset; bin/sim-noise-services:4
- Export: no hit

## `handoff-unread` clears on a partial read (T2)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3840 merged "Handoff checks in one record; size limit,"; #994 merged/draft "Guard refuses each judged call after compaction"
- Main: docs/decisions/precompact-handoff.md:26, :48, :78; docs/decisions/install-hooks-whole.md:21
- Export: subagents/agent-ada884ac8fe3ed3c6.jsonl:48 "While the handoff is unread, handoff-unread speaks first"

## `cheap-lints` run in an agent worktree uses this Mac's `stable` copy of the lint code (T2)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3551 open/draft "Lane lint follows pinned trees through pin_tree;"; #2321 closed/unmerged/draft "Find lint/ from the install root; refuse a partial"
- Branches: origin/lane-lint-pin-tree-steps
- Main: bin/cheap-lints:17 (checkout is this file's clone), :23 (def find_root), :60
- Export: no hit

## Sessions misread the review cap as "three rounds plus a net-value test" and run all three (T2)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #359 merged "rules: cap review at three rounds, name the limits"; #2888 merged/draft "Fold the review-round rules into one record: a"; #1789 closed/unmerged/draft "Round 3 only when owed, labelled findings, and no"
- Main: merge/merge.py:6109 (REVIEW_LAST_ROUND = 3); docs/decisions/agent-model-cap.md:91, :93; docs/decisions/hold-unsafe-after-round-3.md:1
- Export: copy of merge.py text only

## Triage is not told when a roadmap step's work lands (T2)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #1340 closed/unmerged/draft "Show stalled steps and hold triage until each has a"; #3699 open/draft "A stale live file or a closed-unmerged PR fails a"; #3617 open/draft "Triage outbox: file 28 notes from lines 848-1346"
- Branches: origin/archive/handoff-roadmap-ref-fresh, origin/archive/lane/roadmap-live-check-true, origin/archive/lane/roadmap-one-writer, origin/archive/roadmap-guards-degen
- Main: docs/decisions/agent-model-cap.md:54 (roadmap skill row); :157 (roadmap reads the repo tag)
- Export: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:13 "git fetch origin roadmap"

## The waiting page has no "AI picks" section (T2)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #2870 closed/unmerged/draft "Guard: a coordinator pick must reach the waiting pag"; #3543 merged "Waiting page: show each open decision's recommendat"; #3155 closed/unmerged/draft "Export check holds a stood pick closed with no own"
- Branches: origin/archive/handoff-red-main-owner-two-picks, origin/archive/taken-picks-area-tests4-page, origin/taken-picks-area-build, origin/taken-picks-area-build2
- Main: no waiting-page hit
- Export: no AI-picks text

## The live-pin step made pinned worktrees in the Banchi repo, not the claude-settings clone (T2)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #132 merged "Sweep an orphaned TCP listener, and check for a live" (only hit)
- Branches: origin/agent-served-model-check-pintests, origin/archive/handoff-lane-lint-pin-tree-steps, origin/archive/handoff-session-start-pin-skip-log, origin/archive/installer-spine
- Main: docs/decisions/install-refuses-linked-tree.md:1 "The installer refuses a linked worktree, except the live pin"; docs/decisions/stale-install-cost.md:7
- Export: subagents/agent-a616a27a9eaeb567c.jsonl:52 "SessionStart logs each skip of the live pin update"

## Roadmaps and triage do not sync across devices (T2)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: none. Branches: none relevant. Main: none. Export: none.

## Sessions message each other through Claude Code, not through git (T2)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #2261 merged/draft "Refuse SendMessage to a session_ id"; #645 merged/draft "SendMessage judges: an override pass lifts the wo"; #1917 closed/unmerged/draft "Refuse a SendMessage resume of a finished reviewer"
- Branches: origin/archive/handoff-mail-guards-read-send-message, origin/archive/mailbox-all-messages, origin/archive/send-message-refs-resolve, origin/archive/send-message-refs-resolve-r2
- Main: docs/decisions/agent-model-cap.md:72 (SendMessage busy judge, hooks/sendmessage_state.py); docs/decisions/haiku-prompt-hooks.md:14
- Export: tool-list lines only

## A local `merge N --confirm` merges with no proof of the head (T2)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3097 open "Allow the merge tool with --confirm, --head and --b"; #3731 merged "merge --confirm carries a passing record across a c"; #2274 merged/draft "A batch-runner merge must name its head"
- Branches: origin/cull-merge-confirm-head
- Main: docs/decisions/auto-mode-owner-acts.md:28 (Lane Own Merge, --confirm --head on a lane-lint PASS); :23 (Merge confirm, cloud only)
- Export: flag only

## Feedback-inbox Stop check demands a repo send the owner has paused (T4)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3318 merged "Stop hook: a lane brief's Grant line is not a new"; #889 merged/draft "c104: a waiting-page note lands in the feedback"; #999 merged/draft "Feedback guard flags a new item that repeats older"
- Branches: origin/archive/artifact-guard-matcher-names-5-inbox, origin/inbox-counts-db-readback, origin/inbox-skip-bash-echo
- Main: hooks/feedback_guard.py:1719 (Stop block); :141; docs/decisions/precompact-handoff.md:93 ("a page or repo item with no send")
- Export: 43dcc6a5...jsonl:77 (same check firing 2026-11-20 13:04 CST)

## A merge through the merge tool does not close the CI wait that `gh pr ready` opened (T4)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3779 merged "CI-wait hook skips a refused ready mark"; #3063 merged "Stop refuses to end a turn with an open CI wait"; #3562 merged "Merge a lint-passed head without waiting for its"
- Branches: origin/archive/ci-wait-cap-55 (and -fix-prose, -fix-tests)
- Main: hooks/stall_watch.py:1060 (def open_ci_wait); :1175 (call site); hooks/ci_wake.py:26. Merge-tool close path: unknown.
- Export: none

## Brief templates do not name the checks a change will hit (T4)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3810 merged "Trim the lane brief template under its word limit"; #2204 closed/draft "Refuse a builder brief whose done check names no"; #3521 merged "project-ops: check every session role has text and"; #3335 open/draft "Handoff template and lane brief: a hold line"
- Branches: origin/archive/brief-destructive-git-fix, -win, origin/archive/reviewer-brief-blind-build
- Main: lint/check_project_ops_roles.py:2
- Export: PR title only

## "Rules and records move together" fix text could be plainer (T5)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3827 merged "Test: refuse a ready PR whose cited record changed"; #3545 merged "Lane lint passes the PR body to the aligned check"
- Main: lint/compliance_probes.py:1453 (RULES_CHECKED regex, "one line per record"); docs/decisions/lanes-run-no-full-ci-job.md:51. Fix-text location unknown.
- Export: none

## Lane lint drops suites it cannot run, silently (T2)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3785 merged "Run the suites the diff picks in other jobs, in the lane lint"; #3104 merged "Lane lint runs the hooks suites that read a changed file"; #3551 open/draft "Lane lint follows pinned trees through pin_tree"; #3606 merged; #3741 merged (the two breaking merges)
- Branches: origin/allow-lane-lint-perm, origin/archive/handoff-lane-lint-bg-timeout
- Main: bin/ci-job:70 (a --lint run with no picked suite step that ran exits 2, never 0)
- Export: transcript.jsonl:784 quotes CLAUDE.md:56

## Nothing acts on a red main (T2)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3304 open/draft "Rule git-red-main-reverts: merges resume when the revert merges"; #3478 open/draft "A --base-red-ok merge must be the exact revert"; #3812 merged "File red-main review findings as three debts"
- Branches: origin/archive/red-main-one-rerun, origin/archive/red-main-same-sha-green, origin/archive/handoff-red-main-owner-two-picks, origin/ci-red-main-empty-run
- Main: docs/decisions/merge-needs-current-base.md:30 (red becomes top lane at once); :11
- Export: rule quote only

## `fg-bash-while-bg` and the worktree-isolation check leave no way to run a long command (T3)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3597 merged "Refuse long foreground commands while background work runs"; #3767 merged "Test that restart and queued notices end background jobs"
- Main: hooks/guard.py:127; docs/decisions/fg-bash-while-bg.md:14 (owner 2026-11-16 13:47 CST)
- Export: 43dcc6a5...jsonl:163 (refusal seen)

## `readonly-shell-write` refuses a fetcher's own output (T3)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3079 merged/draft "Refuse a shell write from a read-only agent"; #3801 merged "Make scratchpad-owner match the real scratchpad path"
- Branches: origin/readonly-agent-shell-write-tests (and archive -r2, -r3)
- Main: hooks/guard.py:558, :2357; docs/decisions/scratchpad-owner.md:12 (217 false denials on scratchpads)
- Export: subagents/agent-a616a27a9eaeb567c.jsonl:38, agent-a6f03a14d2677b05f.jsonl:72 (same refusal)

## `ready-mcp-mark-guard` refuses `gh pr ready` on a PR with no draft run, and does not say how to proceed (T3)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3756 merged "Test: a ready mark by MCP needs a ready pass on the head"; #3784 merged "Guard: the shell ready mark needs a ready pass on the head"; #3765 merged "Add background-run cases to the ready-mark guard's family"
- Main: docs/decisions/ready-mcp-mark-guard.md:5, :23; hooks/guard.py:289
- Export: none

## `roadmap-one-writer` refusal does not name who can set the `cs-build:triage` tag (T3)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3245 merged/draft "The roadmap-one-writer refusal tells the session to fetch before it asks"; #1095 merged/draft "Guard: only triage pushes the roadmap branch"; #1378 closed/unmerged/draft "Local triage proves its tier by a tier file, on Mac and..."
- Branches: origin/archive/lane/roadmap-one-writer, origin/archive/handoff-roadmap-ref-fresh, origin/archive/roadmap-guards-degen
- Main: docs/decisions/session-tiers.md:44; docs/decisions/runner-state-on-record.md:12
- Export: subagents/agent-a1512255cd3f7d6bc.jsonl:101 "cs-build:triage or cs-build:consultant, and no set_session_tags call"

## handoff-unread and compaction-audit fire with no compaction in the session (T4)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #3840 merged "Handoff checks in one record; size limit, whole-re"; #3362 merged "After a compaction, refuse writes and replies until"; #3062 merged/draft "After each compaction, a Sonnet agent audits the h"
- Main: hooks/guard.py:31 (handoff-unread), :37 (compaction-audit)
- Export: subagents/agent-ada884ac8fe3ed3c6.jsonl:48 "compaction-audit deny. After compaction,"

## A brief's done check names a whole suite that CI already runs (T4)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #2204 closed/unmerged/draft and #2192 closed/unmerged/draft "Refuse a builder brief whose done check names no code"
- Branches: origin/step-done-check-field (and archive/), origin/worktree-step-done-check-field
- Main: no hook or lint; docs/decisions/plan-needs-refuter.md:47 heading only
- Export: subagents/agent-a616a27a9eaeb567c.jsonl:247

## `waiter` refuses a short bounded pause for a background line (T4)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #373 merged "guard: the waiter rule refuses loops, not one short pause"; #2862 closed/unmerged/draft "Stall watch: never end a waiter or a lone pause"; #1797 merged/draft "Allow a background wait for a clock time"
- Branches: origin/waiter-monitor-allowed
- Main: hooks/guard.py:117 (live-stream, waiter deny); :6162 (waiter loop, Rule 9)
- Export: count table only ("waiter 1090/0")

## Past-ruling guard matches by text likeness, not by the act asked (T4)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #2195 closed/unmerged/draft "past-ruling judge: cite only owner rulings"; #2797 closed/unmerged/draft "The past-ruling judge carries rules S1 to S4"; #2352 merged "Give the past-ruling check 60 s"
- Branches: origin/archive/past-ruling-timeout, origin/archive/pick-ack-past-ruling, origin/archive/lane/page-item-past-ruling
- Main: docs/decisions/agent-model-cap.md:69; docs/decisions/guard-remedy-not-to-owner.md:15
- Export: subagents/agent-a5550be937087690f.jsonl:46

## Consultant's stale-handoff stop check fires right after each compaction (T4)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: none; nearest #3110 closed/unmerged/draft "Add a late handoff checkpoint, 20k under the room"
- Main: docs/decisions/precompact-handoff.md:83 ("This is the stale-handoff stop check"; hooks/precompact_handoff.py near :1403)
- Export: none

## An agent cannot be resumed by name once its worktree is gone (T4)

Scanned 2026-11-24 (Haiku, PRs by REST, branches, main, session export).

- PRs: #1974 closed/unmerged/draft "Refuse a resume of any finished agent whose worktree is gone"; #3248 closed/unmerged/draft "Resume guard: refuse a resume of a finished agent"; #829 merged/draft "Add rule session-home: a session whose worktree is gone"
- Branches: origin/lane/resumed-agent-stale-tree, -b1
- Main: docs/decisions/an-agent-outside-its-home-tree-must-stop.md:5; hooks/guard.py:7447
- Export: subagents/agent-a6f03a14d2677b05f.jsonl:9 "A finished reviewer's worktree is gone"

## Page-to-git sync: prior work (scan 15:21 CST 2026-11-24; Haiku PR scan over REST + Haiku export grep)
- Rulings: owner fb-1456-1, fb-1458-2 (2026-11-02, git is each artifact's home); fb-1512-1 (copy lives on the record branch, pushed by the page writer with no PR); registry 2026-11-15 13:16 CST. Export design option A: commit only on change, "no timer, no watcher".
- Merged (claude-settings): #1107 keep a copy in the repo (11-02); #1158 git is every artifact's home (11-04); #1154 export page HTML and files (11-04); #1287 Stop check: writer exports after a page write (11-06); #2360 --account, --rebuild (11-09); #2424 merge another account's copy (11-09); #3529 export check (11-16); #3530 six collections append-only (11-16); #3468 receipts (11-16); #3547 links per account (11-16); #3620 item numbers (11-17); #3794 export deletes closed items (11-23). Home: #597 (11-17), #743 both accounts registered (11-21).
- Open: #3270 (draft) each Send wakes the page writer, which exports the git copy (the owner's "more work attached" PR).
- Closed unmerged: #2829 (page db the one store, git a backup), #3212 (git home, db live view), #2907, #1443/#2721 receipts, #3618; export-check series #1386 #1784 #2055 #2677 #2865 #3124 #3155 #3171 #3197; export-scan series #1581 #2021 #2139 #2140.
- Conflict: Home Triage - Gmail said (15:15) nothing runs the export on a write or hook; #1287 (merged 11-06) is a Stop check that makes the writer export after a page write. The gap is that only the writer's own turn triggers it; the gmail account's page has no writer that can export (ArtifactData missing on gmail).
- Export grep: an export_page.py run on a claude-settings page exists (date unknown), so claude-settings may have had a page; unverified.

## Session-export scan of 114 gripes (Haiku Explore, 15:23-15:35 CST 2026-11-24; export is slightly stale, keyword hits only)

- Parallel agents share one scratchpad: agent-ada884ac8fe3ed3c6.jsonl:100 (2026-11-12 incident: a builder ran rm -rf in another agent's folder, citing decisions/scratchpad-owner.md:18); agent-a519c33481252d65d.jsonl:36 (note scratchpad-shared-per-session: one scratchpad per session)
- PR merged after the merge tool refused it: related only: agent-a7a08c20022b1ff8e.jsonl:71 (PRs 3438 and 3451 merged after PR 3435's head); no hit on the gripe
- waiting-page merge: weak: agent-a616a27a9eaeb567c.jsonl:42, :49 are two waiting-page item rows with "merge-" slugs; no text on the gripe
- Load brake is a start gate: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:944; Q&A cites CLAUDE.md:44 and machine-load-brake.md:10 (2026-11-15): the brake never reads load for start_session at PreToolUse; "It flags; it does not stop."
- No guard enforces the compile load gate: related only: agent-aefbd971f07dd2855.jsonl:145, the lane-lint load gate (decision lanes-run-no-full-ci-job), a separate gate that reads load average
- start_session skips the model cap: related only: agent-a841563250824151d.jsonl:45, a model table row saying start_session sessions run the main model unless the owner names one; no line says the cap is skipped
- Replies can name Home Assistant's old page paths: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:1000 and :1002, PR 3683 "Flag old Home Assistant page paths in replies", status ready, checks PASS
- "Known red on main" travels unproven: related only: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:1026, a report line naming a suite "red on main one run in three"
- red-run drops a tracked symlink: transcript.jsonl:812 and agent-a5550be937087690f.jsonl:118: a git archive extract aborted on the AGENTS.md symlink and was re-run with --exclude; the mislabel is unknown
- Janitor `--attended` run removes no merged worktree: transcript.jsonl:23 and :447 offer the sweep command only; no removal result found; unknown
- Live pin falls behind with no log line: agent-a616a27a9eaeb567c.jsonl:52 and :71: owner picked option b on #3071 (2026-11-12 22:00 CST): SessionStart logs each skip of the live pin update
- `verdict` prints SKIP: weak: agent-aefbd971f07dd2855.jsonl:137, verdict script source counts runner skip summaries and SKIP lines; no Playwright case or fix found
- Orphan agent worktree: related only: agent-ada884ac8fe3ed3c6.jsonl:116, rule agent-worktree-discard-is-noted
- record-writer agents and relayed owner words: related only: transcript.jsonl:103, glossary row: record-writer writes Markdown only and runs Haiku
- Local roles for app-started sessions: rule text only: agent-a5550be937087690f.jsonl:9
- Spawned sessions do not know who the page writer is: agent-a616a27a9eaeb567c.jsonl:219, decisions-reach-a-clickable-pick.md:11: refusal routes each question to the page writer by send_message
- One page in two accounts: agent-a6f03a14d2677b05f.jsonl:76, reference table row "Two accounts each wrote a page for one repo" pointing to reference/copies-and-accounts.md; no PR or branch
- Skill `ios-apps` one-build rule read as Mac-wide: agent-a616a27a9eaeb567c.jsonl:179, says no check enforces the one-build rule
- Tools differ by account or session: agent-a6f03a14d2677b05f.jsonl:5 and :16, deferred tool list and artifact-database text; no gripe record
- Session folder moves with no act: related only: agent-aefbd971f07dd2855.jsonl:268, worktree-removal incident
- A gripe can be sorted or planned with no prior-work scan: agent-aefbd971f07dd2855.jsonl:288, ruling that a build spawn names its prior work; "session export" part: none
- octopus-push: agent-a616a27a9eaeb567c.jsonl:167 cites docs/decisions/octopus-push-refused.md:12, known fork-flow limit
- Isolation check refuses ordinary commands: rule text only: agent-aefbd971f07dd2855.jsonl:15; no refusal record
- Load brake blocks disk recovery: agent-aefbd971f07dd2855.jsonl:145, machine-load brake ruling (2026-10-21 spec, 2026-10-23 disk); no record of disk recovery being blocked
- other-checkout guard blocks work: agent-aefbd971f07dd2855.jsonl:268, 2026-11-01 22:00 CST incident in lane cc-update-behavior-diff; agent-a616a27a9eaeb567c.jsonl:231, docs/plans/trial-briefs/other-checkout-scratch-false-alarm.md
- brief-destructive-git guard: rule text: agent-ada884ac8fe3ed3c6.jsonl:885, "a brief must not order a discard", hooks/guard.py:4246
- self-role-claim: agent-a616a27a9eaeb567c.jsonl:235 cites docs/decisions/session-tiers.md:187, guard rule for local sessions; record text truncated
- Typed owner override does not lift: agent-aefbd971f07dd2855.jsonl:48, record says a typed override lifts agent-role-model refusals (owner 2026-11-01 17:25 CST, item 127); no record of the four rules failing
- Past-ruling stop guard vs the: no record of the conflict; hits agent-a5550be937087690f.jsonl:58 (SendMessage past-ruling check) and agent-aefbd971f07dd2855.jsonl:172 (past_rulings search)
- "Type `override`" on refusals that block nothing: agent-aefbd971f07dd2855.jsonl:91 and agent-a616a27a9eaeb567c.jsonl:38, notes-write refusal says "type override 15m" and "a one-act override does not reach an agent's call"
- records-page-ready guard remedy: agent-ada884ac8fe3ed3c6.jsonl:36 guard table row (deny on marking a PR ready); remedy text not found
- Spawn judge gives the same audit Explore brief: agent-a616a27a9eaeb567c.jsonl:159 (EXPLORE_AUDIT_MARKER read by the guard and the spawn judge); agent-a6f03a14d2677b05f.jsonl:261 (judge is hooks/call_judge.py, claude-sonnet-5-5); no verdict-conflict record
- Session-board question box: agent-a5550be937087690f.jsonl:77 (session-board mod refuses a question box while agents or background commands run; record session-board-mod-limits, agent-a6f03a14d2677b05f.jsonl:269); check-in counting not found
- Feedback-inbox Stop check reads: transcript.jsonl:77-78 (Stop hook, "Feedback inbox (decision owner-feedback-inbox) ... has no items"); PR 3691 "Inbox counts claude-artifacts read-backs" and PR 3701 "Inbox: red cases for bash-input echoes" (both ready)
- Red-run commit guard reads paths: related only: agent-a5550be937087690f.jsonl:95 (lint_red_run treats any non-.md path as a Red-run trailer); PR 3747 "Add red-run command cases (tests only)"; "sed pattern" none
- Spawn judge reads a subagent's tidy: related only: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:13 (waiting page holds open owner questions; summaries are claims)
- Merge tool's silent-undo check: PR 3707 "Silent-undo check reads octopus merges" (ready); docs/decisions/silent-undo-check-design.md:40 (quoted in agent-a616a27a9eaeb567c.jsonl:183); "superset" none
- `shared-tree` guard reads quoted text: PR 3706 "Shared-tree guard reads each segment's own cd" (draft); quoted-text exemption at agent-a30e77a92173f97f1.jsonl:33; no exact incident
- parallelism-no-mid-task-talk: rule text only: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:23; no incident
- Feedback inbox hook demands items: transcript.jsonl:566 (a Stop hook still demands items in handoffs inbox.md while a decision says the log replaces it); transcript.jsonl:77
- Refusal costs on one-line changes: weak: agent-aefbd971f07dd2855.jsonl:99 (one-line stamp.json change in another repo)
- Red-run guard may flag a pushed commit: weak: agent-a7a08c20022b1ff8e.jsonl:71 (push-skip job); agent-ada884ac8fe3ed3c6.jsonl:140 (worktree-remove guard and pushed-commit blobs)
- builder-test-edit: guard tally, agent-a4ee26822ae544e37.jsonl:65 and 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:683 (fired 3 times); no incident text
- Test-author role refused a docs/map edit: role text only: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:18; refusal not found
- `ready-mcp-mark-guard` does not count: agent-ada884ac8fe3ed3c6.jsonl:36 (MCP draft-false mark denied); "make merge" none
- Drops-lines remedy collides: agent-a5550be937087690f.jsonl:3 (Drops-lines trailer is the only record-path exception); silent-undo-check-design.md:40 (CI's way out); body-file reader not found
- No foreground-wait guard: PR 3686 "Refuse a long foreground wait-until" (ready; a FAIL review line, transcript.jsonl PR table); conflicts with the title, not checked further
- No allowed way to wait for a peer: rule text only: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:23
- Nothing reminds a private repo's stamp: related only: agent-aefbd971f07dd2855.jsonl:95 and :107; agent-a616a27a9eaeb567c.jsonl:97 (private repos hold until a setup PR per repo)
- Pick guard misses a question sent to the page writer: partial: agent-ada884ac8fe3ed3c6.jsonl:112 names debt page-writer-archived (guard finds the writer via the `page-writer` key)
- Pick guard fires only at Stop: related only: agent-aefbd971f07dd2855.jsonl:196
- Report, inbox, handoff and compaction Stop guards: partial: agent-a5550be937087690f.jsonl:46 (tests for the feedback inbox and Stop guard); agent-a6f03a14d2677b05f.jsonl:87
- Past-ruling guard and `parallelism-keep-going`: partial: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:103 (question reaches owner with no past-ruling check); no conflict report
- Report-shape guard fires on a turn: agent-a6f03a14d2677b05f.jsonl:155 heading "Report-shape guard: no report (landed turns)"; reply sent twice, guard still refused
- `lane-start` topic check: partial: agent-a841563250824151d.jsonl:51 (rule lane-start-settings refuses create_session); no topic-check text
- Janitor sweep `--confirm` fails: partial: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:23 offers sweep.py preview, then `--confirm`; no failure report
- `sim-test --help`: related only: agent-a0296aa760c9ce335.jsonl:179 and :199; no --help text
- sim-lease cannot take a chosen Duo slot: agent-a0296aa760c9ce335.jsonl:128 roadmap row PR 3689 `sim-lease-duo-beside-pro`, "sim-lease grants the Duo beside the Pro"; status not in window
- Merge tool prose judge: agent-a616a27a9eaeb567c.jsonl quotes the agent-model-cap decision: prose judge is a PreToolUse hook on Edit and Write (maps to a different hook, not the merge tool)
- Merge tool idle-lanes warning: partial: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:13 lists plans/idle-lanes-*.md as lane reports; no warning text
- `stall_watch` needs a second check-in: partial: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:103 hook command; no toggle report
- hand-made-worktree and git-env-set guards: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:683 guard tally table lists both with counts; no gripe text
- agent-model-floor refuses Haiku: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:547 (PreToolUse hook refused an Agent start: "Sonnet is the floor for this role."); line 944 lists the haiku floor at agent-model-cap.md:114, 118
- Time guard: weak: agent-ada884ac8fe3ed3c6.jsonl:112 names a write-time guard (decision page-item-design) that fails open; not the title's guard
- Process-args guard refused: agent-a30e77a92173f97f1.jsonl:39, :104 (remedy text says use `ps -o pid,comm` or `pgrep`); the refusal itself is not in the export
- Unstarted work held behind unrelated work: weak: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl has the "Unstarted:" report-label rule; line unknown
- `ask-alone` misnames the act: weak: 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl:933 guard table row for ask-alone naming docs/decisions/ask-commands-run-alone.md:5
- ios-ship passes a dead build number: related only: agent-a1512255cd3f7d6bc.jsonl:48 (PR 571, ios-ship); agent-aefbd971f07dd2855.jsonl:32 (bin/ios-ship listing); "build number" none
- export_page.py check_designs: agent-a6f03a14d2677b05f.jsonl:163: check_designs.mjs runs once per judged item through skills/waiting-page/page_check.py (decision page-check-at-export)
- sim-lease blocks the Duo while the Pro slot is held: agent-a0296aa760c9ce335.jsonl:128: a test row says sim-lease grants the Duo beside the Pro; sim-lease-tool ruling 4 (Nov 7) also mentioned, line unknown
- Report-shape guard** (`reports-order: agent-a6f03a14d2677b05f.jsonl:155: section on the no-report BLOCK_REASON; a later line says lint/report_guard.py still refuses
- Seven paused guard steps: weak: the `paused` step field is described in 43dcc6a5-2739-46b5-a31b-2b20531a675e.jsonl; line unknown
- SendMessage has no read receipt: weak: agent-a1512255cd3f7d6bc.jsonl:89 is the mail-read-receipt ruling on read receipts between sessions; no SendMessage text
- roadmap-one-writer: guard rule row, agent-a7a08c20022b1ff8e.jsonl:98 (deny on a git push to the record branch unless the session is triage); agent-a6f03a14d2677b05f.jsonl:44
- Pick guard: agent-a616a27a9eaeb567c.jsonl:219 refusal text "every question goes to the page writer"; agent-aefbd971f07dd2855.jsonl:196 notes the lane pick guard's wrong fires
- Titles with no hit in the export ("none", or only unrelated text): 39 of 114.

## Dropped-concept cross-check (17:28 CST 2026-11-24; Haiku export list, sonnet compare with REST and origin/roadmap states)

**Dropped-concept check: PR and roadmap-step states against the owner's tracking, as of 2026-11-24**

Caveats:
- PR states are from the GitHub REST API. Step states are from `origin/roadmap` (`roadmap/data/steps/<id>.json`, `status` field).
- The four tracking files are written as a gripes list (guard and tool bugs) in plain words. They almost never cite step ids or PR numbers. "UNTRACKED" below means no word-level hit by grep in those four files; it does not mean the roadmap lacks the step.
- The export marked `#3235` as merged. The API shows it closed unmerged.
- `hook-inputs-carry-token-counts`, `token-spend-sources-a` and `token-spend-sources-b` have no step file. They look renamed to `token-spend-sources`, which is blocked (unverified).
- The `*-red-main-plan.md`, `*-gripes-ready.md` and `*-load-brake-ideas.md` files were not in your list. I did not read them, so some "untracked" concepts may live there.

**Overall PR states (90 PRs)**
- 51 are open: 48 drafts and 3 ready (#3097, #2851, #3656).
- 27 are merged.
- 12 are closed unmerged: #3466, #3678, #3691, #2775, #3236, #2850, #3212, #3235, #2015, #2156, #2699, #2562.
- Only 3 PRs are open and not draft. Nearly all the open work is drafts.

**A. UNTRACKED and not done (possible dropped concepts)**
1. **Combine train.**
   - Merged: #3740 (ruling), #3742 (red cases), #3744 (close batch members after the integration PR merges).
   - Open drafts: #3252 (`--batch-label`), #3379 (combined-PR marker), #3458 (combine docs notes).
   - Steps: `combine-train-build` is todo (no lane), `batch-runner-scales` is ready, `batch-runner-rolling-train` is done.
   - Purpose: merge several reviewed lanes through one integration branch.
   - The only nearby gripe is "Merge tool has no batch proof mode" (gripes line 193).
2. **Spend and token usage tracking.**
   - No PRs.
   - Steps: `token-spend-sources` is blocked, `usage-brake` is doing, `spend-log-per-batch` is doing, `spend-line-format` is doing, `haiku-spend-source` is todo, `usage-hook-read-measure` is done.
   - Purpose: measure token spend and brake on usage.
   - Zero hits for "spend" or "usage brake" in the tracking files.
3. **PR ledger round ages.**
   - #2869 is an open draft. Step `pr-ledger-round-ages` is doing.
   - Purpose: flag a stalled review by measured round age, not a guessed 72 hours (owner ruling on item 572).
4. **Guard observe mode.** #3653 is an open draft. The decision is that new guard rules ship log-only. Zero hits.
5. **Cloud snapshot age.** #3370 is an open draft. Step `cloud-snapshot-age-check` is doing. It warns once when a cloud snapshot's `settings.json` is stale. Zero hits.
6. **Hook-bound census and fixed-number limits.** #2861 and #2884 are open drafts. Step `fixed-number-limits-census` is doing. Purpose: retire guessed numeric limits and record why four hook bounds stay.
7. **Steps `done_check` and `ci_only`.** #3319 is an open draft. Zero hits.
8. **Review-layer recall eval and stale-cite lint.** #3660 and #3673 are open drafts. Step `reviewer-probes-blocked` is doing. The role plan has one "eval" hit (unverified whether it is the same thing).
9. **Briefs: hold line carries `Ends:`.** #3335 is an open draft. Steps `hold-names-its-end`, `brief-from-step`, `brief-reviewer-checklist` and `fix-brief-suite-scope` are all doing. Zero hits.
10. **Merge-tool smaller items.**
    - Open drafts: #3222 (lane lint before merge), #3231 (two sessions in commits), #3489, #3519, #3572, #3693 (permission for the lane lint command), #3304 (merges resume when the revert merges), #3478 (`--base-red-ok` must exactly revert the breaking merge).
    - Steps: `one-owner-per-pr` is blocked, `priority-vs-merge-order` is doing, `review-record-failed-post` is doing, `lint-carries-page-commit-no-stamp` is ready.
    - These are not named in the tracking files.
11. **Records and docs hygiene.**
    - Open drafts: #3470 (glossary check from installed copy), #3471 (stale switch and stable claims), #3579 (PR template copies byte-equal), #3617 (triage outbox, 28 notes), #3659 (old notes file write-time log).
    - Steps: `check-glossary-installed-root` and `widening-rule-guideline` are doing, `notes-sightings-expiry` is doing, `step-state-reads-live` is todo.
    - Mostly zero hits.
12. **Guard cases.**
    - Open drafts: #3339 (fenced Round marker in a spawn brief), #3244 (report guard names a run on base), #2933 (fake clock for the page-item budget test).
    - Open ready PRs: #2851 (pass claim cites its verdict line), #3656 (red tests compared with the base branch).
    - Steps: `spawn-guard-marker-any-line` is doing, `base-hash-on-base` is doing, `glued-amp-url-remedy` is todo (#3606 merged), `guard-remedy-not-to-owner` is ready, `owner-override-one-route` is doing.
13. **Queue scoring and ready-step flow.** `queue-score-plus-agent` is blocked, `ready-no-queue-wait` is todo, `backlog-drain` is doing, `ready-step-hang-no-timeout` is doing, `tiny-fixes-b` is doing, `convert-time-pinned-tests` is doing. No PRs. Zero hits.
14. **Batch macOS jobs on the owner's Mac.** #3409 is an open draft with a fallback. There are many "macOS" hits, but I did not confirm they are this concept.
15. **Allow entries naming `--priority-rows`.** #3380 is an open draft. Zero hits.

**Dropped, probably deliberate**
- **Inbox counts claude-artifacts read-backs:** #3691 is closed unmerged. Its sibling #3701 merged.
- **`upstream-session-raises`:** the step is dropped. Its own note says a raise to Anthropic cannot be undone.
- **Old closed drafts, likely superseded by rebuilds:** #2775, #3236, #2850, #3212, #3235, #2015, #2562, #2156 (rebuilt as merged #3606), #2699 (revived as #3578).
- **CI skip-suite PRs #3466 and #3678:** closed unmerged, but step `ci-debt-step-duplicates-guard-suite` is still doing. A consultant redo of #3466 is mentioned in the gripes file. Unverified whether the step has a live PR.

**B. Tracked, but the tracking misses open work**
- **Red-main merge flow** (gripes "Nothing acts on a red main", the red-main-plan file): misses open #3097 (ready) and #3478. Steps `allow-merge-base-red-ok` (blocked) and `base-red-ok-checks-revert` (doing) are also not named.
- **Lane lint** (gripes "drops suites silently", queue section 5): names only #3551. Misses #3222, #3231, #3489, #3519, #3572 and #3693. Steps `lane-lint-merges-main` (doing), `lane-lint-names-clashing-open-pr` (ready) and `lane-lint-runs-local-tools` (ready) are also missing.
- **Waiting page** (gripes "unread answers", "AI picks"): misses #3270 (Send wakes the page writer), #3328 (`update_trigger` refused in a lane), #3578 (list asks with no reply at wake), #3581 (acknowledgement is not an answer) and #3582. Steps `open-asks-listed-at-wake` and `pick-ack-past-ruling` are missing too.
- **Review cap** (gripes line 94): misses #3421 and step `root-clause-done-at-fix-check`.
- **Roles on resume** (role plan, queue): misses open #3709 (launcher read), #3188 (cloud compaction refreshes hooks), #3286 and #3421. Steps `role-file-kept-on-resume`, `self-role-help-passes` and `lane-no-popup` are also missing.
- **Models and Opus override** (gripes agent-role-model, start_session cap): misses #2928, #3316, #3575. Steps `model-call-auth-check`, `model-layout-to-table` and `round-one-model-prose-matches-table` are also missing.
- **Force-push remedy** (queue section 10): names #3580. Merged #3706 and #3707 are not mentioned.
- **Load brake and sim lease** (gripes and queue): step `sim-lease-load-brake` (doing) is not named.
- **Stale session checkouts** (gripes line 73, the "no fast-forward" left item): step `fast-forward-clean-start` is not named.

**C. Counts (about 40 concepts, judgment-grouped)**
- Done: 7. These are the janitor leftover-temp sweep, simulator fold and Duo lease, the Home Assistant path flag, the foreground-wait guard, the Q5 merge-onto-red-main ruling PR (#3741), the combine-train red cases and ruling, and the load-brake test.
- Open and tracked: 9 (section B).
- Open and untracked: 15 (section A).
- Dropped: 2 sure (`upstream-session-raises` and #3691), plus the closed old drafts probably superseded.
## Briefs Ends line and queue scoring (sonnet read, 17:36 CST 2026-11-24)

**Idea 1: briefs carrying an "Ends:" line**

Problem: a hold, freeze or "waiting" line in a handoff or brief can outlive the event that justified it. The coordinator's "stays held until the plan" lasted until 21:05 CST on Nov 13. The owner had lifted the freeze at 20:41 and main went green at 20:12. Nothing made anyone recheck the hold.

- hold-names-its-end, doing, PR #3335: adds one paragraph to `hooks/precompact_handoff_prompt.md` and one line to `skills/project-ops/templates/brief.md`. Both say a hold line carries `Ends: <event>` and the hold is lifted when that event happens. It adds no check, because a prior lane found 70% false alarms on 53 hits. A check waits for 20 or more real handoffs. #3335 is still an open draft, last touched Nov 16 (REST read).
- brief-from-step, doing, PR #3319 (draft, open): a tool builds each lane brief from its roadmap step and quotes the governing rulings word for word. A model-judged check then compares the finished brief with the rulings store. The tool `skills/project-ops/scripts/brief_from_step.py` is on main (part 1). I could not tell whether the ruling-compare check (part 2) has landed.
- brief-reviewer-checklist (G4), doing, no lane or PR: a test-author brief should carry a reviewer checklist, because 8 of 11 round-1 reviews failed. Its note says "Full text pending from the consultant", so the step has no real spec yet.
- fix-brief-suite-scope (G5), doing, no lane or PR: fix briefs should limit which test suite runs. It has the same pending note and no spec.

On main:
- No "Ends:" field exists in any template, handoff prompt or rule. The only hit is the note `docs/notes/ends-field-3335-handed.md`, which records the hand-in.
- main has the brief tool and `docs/decisions/lane-brief-from-step.md`.
- main has no reviewer checklist or suite-scope line in the templates (grep of skills/project-ops/templates and docs/decisions found none).

Verdict: still needed. The Ends: line is not done and not superseded. It is a two-paragraph docs change that has sat as an open draft since Nov 13, and merging it would close the gap. brief-from-step is partly done (the tool is on main, the ruling check is unverified). G4 and G5 are stubs that need a spec from the consultant before any lane starts.

**Idea 2: queue scoring and backlog drain**

Problem: the build order of steps drifts when triage forgets to re-weigh it. The queue also fills with built lane PRs: 356 sat unbatched on Nov 13, and some repeat each other. Ready PRs also wait behind unrelated ones.

- queue-score-plus-agent, blocked, PR #2828 closed unmerged: the roadmap build scores each step from facts it already holds. Those facts are: it cites a ruling, how long it has been ready, how many steps wait on it, and whether the owner flagged it. A triage agent checks the top at each batch merge. It is blocked on upkeep-keys-live-status. Main has no queue score in the roadmap build (grep of skills, hooks, docs found none). Main's session-tiers only defines "queue" as steps with a ruling and no lane.
- ready-no-queue-wait, todo: the owner said a ready PR should not wait behind unrelated PRs. A later ruling (own-ready-gate-unrelated-prs, 18:39 CST Nov 15) narrows it to PRs that touch different areas. Main's session-tiers line 147 now says the batch runner "marks ready after review ... with no queue gate". That is probably done, but I did not trace which PR landed it.
- backlog-drain, doing, ruling backlog-drain-plan (the owner's "approved A", Nov 13): close repeats, sort what is left, and combine keep rows into one PR per step group. It finishes when unsorted rows in `roadmap/backlog/lost-prs.json` reach 0. The ledger PR #3154 is closed unmerged. Main has `merge/test_lost_work.py`, so some tooling exists. I did not read the ledger's current unsorted count.
- ready-step-hang-no-timeout, doing, PR #3415 (open draft): the debt-close lint prints a heartbeat every 60 seconds while a Retire span runs. `merge --ready` hung for 36 and 11 minutes with no output. Main's `lint/check_debt_retire.py` exists, but I did not confirm the heartbeat is in it.
- tiny-fixes-b, doing, PR #3465 closed unmerged: writes the ruling (a standing session sends one agent for a docs-only edit and merges it itself on green) into session-tiers. Main's session-tiers line 188 says the "Work follows size" bullet is "left for PR #3465". So the ruling text did not land.
- convert-time-pinned-tests, doing, PR #2975 (merged): turns the 59 fixed sleeps in tests into outcome checks. The merged PR only added a keep-marker to the finder, `lint/find_time_pinned.py`. The conversion itself is unverified. A rough grep found 10 `time.sleep` calls in tests, but that is not the finder's own count.

Verdicts:
- queue-score-plus-agent: still needed. Its PR closed and it is blocked.
- ready-no-queue-wait: probably done on main, though the step still reads todo. I did not trace the PR.
- backlog-drain: partly done, and the ledger count is unread.
- ready-step-hang-no-timeout: unverified. Check #3415.
- tiny-fixes-b: still needed. The ruling never reached session-tiers.
- convert-time-pinned-tests: partly done. Run the finder to see what is left.

The steps are in the `roadmap` branch under `roadmap/data/steps/`, not `data/steps/`. Status fields there were last updated Nov 12 to 18, so they may lag main.

## Records hygiene relevance (sonnet read, 17:36 CST 2026-11-24)

All five PRs are open drafts, and none of the five is merged. I checked `origin/main` as of the fetch; I did not run any checks or tests.

- **#3470 glossary check from installed copy:** still needed. `lint/check_glossary.py:60` on main still sets `ROOT = os.path.dirname(HERE)` and has no `find_root`. The PR is open and draft, last updated Nov 16.
- **step check-glossary-installed-root:** still needed, same evidence as #3470. The step is `doing` and points to #3470.
- **#3471 rewrite stale switch and stable claims:** partly done.
  - `stable-branch.md` already carries a newer ruling (owner, Nov 16: stable follows each green push run of main), so the PR's "211 commits behind" State line is stale.
  - `draft-until-reviewed.md:11` already reads "State: live".
  - `all-repos-switch-together.md` still says "State: target, not live, for every other child repo", so that one is still needed.
  - Rebase and keep only that decision, adding the Nov 14 ruling `own-820-c-five-repos`; drop the other two.
- **#3579 check_layout keeps two PR template copies byte-equal:** still needed. The two template copies still differ at line 18 (`diff` is non-empty), and `lint/check_layout.py` has no copies check. The PR body says `lint/test_checks_step_scope.py` fails and needs a test-author first.
- **#3617 triage outbox files 28 notes:** still needed, and the checkout is a bit stale. The three notes I spot-checked (`cloud-claude-md-edit-refused`, `red-job-wake-no-timeout`, `guessed-path-in-send`) are absent from main. Main has about 1028 files under `docs/notes/`, so the PR may conflict on slugs.
- **#3659 pin write-time log for old notes file:** partly done or superseded. Main's commit 0853024a24, "Add the note folder kind and refuse new lines in the old notes file", changed the guard from log-only to refusing. The PR's log-only family `note-form-at-write` was not found in `hooks` or `tests` on main (`tests/guard/s43700-note-form-at-write.py` is not on main), so those cases would need re-pointing to the refusal. It is a test-only PR, so re-point it or drop it.
- **step widening-rule-guideline:** partly done, and the step is stale. Main's `hooks/question_form.py:349-357` already has the widens mark, but `WIDENS_TEXT` still says "never the tool to fit a repo". The owner wanted a softer "guideline" wording. #3201 was closed unmerged on Nov 19, so the step's `doing` status is false.
- **step notes-sightings-expiry:** partly done. Decision `notes-sightings-expiry` is cited at `docs/notes/README.md:10`, and `docs/debts/README.md:22` has the `Seen: ... xN` line. I found no expiry in `janitor/sweep.py` or `check_record_slugs.py`; the only "expir" hits in `sweep.py` are in unrelated ref-keeping code. #1619 was closed unmerged on Nov 19, so the step is stale at `doing`, and the expiry and debt-fix-lane parts are still needed on the new notes layout.
- **step step-state-reads-live:** still needed. The step is `todo` and nothing on main flags a `doing` step with no open PR. The incident was that step `ci-linux-windows-once` read `doing` after #3042 closed on Nov 14. The same defect applies to the two steps above, whose PRs closed Nov 19.

Finish first: #3470 (with its step). It is the smallest self-contained fix, nothing blocks it, and it fixes a lint that fails outright from the installed copy.
Next: step-state-reads-live, because it would have caught the stale `doing` states on the widening and sightings steps.

## Guard cases and smaller items relevance (sonnet read, 17:37 CST 2026-11-24)

Report (origin/main 863d1db6b8, fetched; all 14 PRs open, none merged):

**Guard cases**
- #2851 pass claim cites verdict: still needed. No `pass-claim-cites-verdict` record or `bare-check` on main. The PR says round 3 PASS, lane lint PASS and merge-clean at its head, but it has been idle since Nov 20 (it was handed to runner 10).
- #3656 red tests for guard cases vs base: still needed. Main has no `GUARD_LIST`, `check_guard_cases_from_base` or `guard-cases-from-base` record. It is test-only, red by design, and needs the check and listing mode built.
- #3339 fenced Round/Try marker (step spawn-guard-marker-any-line): still needed. It is a draft with a round 1 PASS. Main's `marker_scan` at guard.py:4334 has no fence skip. `opens_fence` exists in shared_names.py but is not used in `marker_scan`.
- #3244 pre-existing claim names a base run (steps base-hash-on-base, pre-existing-needs-main-run): still needed. Main has `checks-share-the-clause-parser.md`, but report_guard.py has no pre-existing refusal and there is no `pre-existing-needs-main-run` record. It is a draft that has passed round 3. It carries 3 debts.
- #2933 fake clock for page-item budget case: still needed, but low value. Main's s25798-page-item-design.py:352 still has `time.sleep(0.6)`. The PR measures the saving at 0.3 s (21.4 s to 21.1 s), so drop it unless test speed matters.
- Step glued-amp-url-remedy: still needed. It is todo, with no PR. I found no quoting remedy in guard_kill.py, and my grep for it returned nothing, so treat that as "no hit found" and not as proven absent.
- Step guard-remedy-not-to-owner: partly done. The decision is on main and report_guard.py:27 follows it. The step is still `ready`, with a red test required on every Stop reason. #2851 extends it.
- Step owner-override-one-route: unverified. The step is `doing` on PR #2850 (not in your list). I did not check whether #2850 merged. Hooks name `owner-override` on main, but I found no proof of the single route or the receipt line.
- Step spawn-guard-marker-any-line: this is #3339's step, same verdict.
- Step base-hash-on-base: this is #3244's step, same verdict.

**Smaller**
- #3653 guard observe mode: still needed, but it is a decision record only. `guard-observe-mode.md` is not on main, and I found no log-only mode in guard.py. It ties to your guards' false-alarm focus.
- #3370 stale cloud-snapshot warning (step cloud-snapshot-age-check): still needed, as a draft. Main has `cloud-start-hooks-run-fresh.md` but no stale-warning in install.sh. The step says "now" priority. The waiting item `cloud-snapshot-rebuild` may overlap.
- #2869 PR ledger round-age limits (step pr-ledger-round-ages): partly done. Main's pr-ledger.md and merge.py:6909 hold only the batch limits of 24 h. The 72 h limits are already retired (ruling own-572-a). What remains is measuring review-round ages. The PR is a docs-only change.
- #2861 and #2884, retire count pins (step fixed-number-limits-census): partly done. #2842 (STE001 30-word cap) merged, and the main records for rm-on-a-variable, merge-confirm-repo and env-file-stays-unread exist. But `limits-census.md` and the `claude-md-shrink` record are not on main. The step's lane is archived, so re-scope it.
- #3319 `done_check` and `ci_only` fields: partly done. `brief_from_step.py` on main already reads both fields. The PR adds the roadmap build.py upkeep list, which I did not find on main.
- #3660 review-layer recall eval: still needed. `lint/review_layer_recall.py` is absent from main. It is a draft with a rescore decision.
- #3409 batch macOS jobs on the owner's Mac: likely drop or re-check. Main has no mac-runner.py or batch-macos-skip.py, and checks.yml still uses macos-latest. You moved CI off for some private repos, which may make it moot.
- #3380 `--priority-rows` allow entries: still needed, but low value. I found no `priority-rows` in settings.json or the decision on main. It is a draft with one allow entry.

Top items worth keeping:
1. #2851 (pass claim cites verdict). It is ready, review is done, and it stops a real misread of `echo $?`.
2. #3244 with #3339, the guard-precision fixes that cut false alarms. #3656 is the third, and it guards loosened guards.
3. #3653 (observe mode) and #3370 (stale-snapshot warning). Both are small and fit your false-alarm and guard focus.

## Consultant verdicts on older merge-tool PRs and steps (17:46 CST 2026-11-24; one sonnet Explore audit; "inferred" = no test run; main 863d1db6b8; nothing closed, each needs the owner's word)
- #3222 review-record never runs lane lint: STILL NEEDED, weak (4925 behind, 6 conflicts; rebuild).
- #3231 + step one-owner-per-pr: STILL NEEDED, owner-contested (owner said "isnt built right"; re-review not recorded).
- #3489 + step lint-carries-page-commit-no-stamp: SUPERSEDED by commit 87d50cf0dd (Nov 21); step still reads ready.
- #3519: STILL NEEDED (owner item 868 pick a has no home on main; rebuild).
- #3572: STILL NEEDED, clashes with hooks/test_mutate_shared.py:953 (inferred).
- #3693: UNKNOWN, owner to re-confirm (the allowed command only read then; it now pushes).
- #3304: SUPERSEDED (rule git-red-main-reverts and decision no-merge-onto-red-main carry Q5 v).
- #3478 + step base-red-ok-checks-revert: DROP (inferred; ruling 791-2 not listed as replaced; owner confirms).
- #3097 + step allow-merge-base-red-ok: DROP (inferred; owner-requested, owner decides).
- step priority-vs-merge-order: DROP (inferred; PR 3378 closed unmerged Nov 19).
- step review-record-failed-post: DROP (inferred; PR 3235 closed unmerged Nov 19; site gone).
- step lane-lint-merges-main: SUPERSEDED by PR 3552 (merged Nov 22).
- step lane-lint-names-clashing-open-pr: part 1 SUPERSEDED (merge.py cross_measure names PR and file); part 2 UNKNOWN; blocked on owner item 811.
- step lane-lint-runs-local-tools: STILL NEEDED (vehicle PR 3551, draft, conflicts; clashes with consultant PR 3860 in bin/ci-job).
Pattern: #3097, #3304, #3478 and two steps rest on the red-main brake ruling Q5 v (Nov 20) removed. Four step states are stale. merge/merge.py is touched by 11 open PRs.


## Refuter on PR 3231, one session per PR (17:59 CST 2026-11-24)

**REFUTED.** On today's main, the check would almost never fire, so it does not deliver "each open PR is assigned to one session only".

The launcher's message added three things beyond the task brief and the PR body: a hint to look for rules added since Nov 14, its own verdict words, and a request for a one-line recommendation. I judged the plan without the hint.

**Premises**
- **The Claude-Session trailer identifies the session: fails today.** This is the check's only input (`commit_sessions` in the PR's diff to merge/merge.py).
  - Nov 1-14: 7257 of 7428 non-merge commits on main carried the trailer.
  - Since Nov 20: 163 of 690 did, and all 163 came from one session.
  - The newest one is fde863fb0e, Nov 22 20:16 UTC. None of the last 400 commits carry it; they have only Co-Authored-By, Verified, Red-run and Drops-lines.
  - The plan counts commits with no trailer as "no session". So a second session pushing onto a lane today passes silently.
- **The rule still fails the original incident: holds on the real PRs.** On the first-parent path, #2366 (octopus-merge-push-refused) shows 2 sessions and #1166 (merge-repo-dir-flag) shows 3. Measured with `git log --first-parent`.
- **Combined PRs put their members on second parents: holds.** merge/combine_train.py:16 builds one no-ff merge per member. The PR body cites a `--no-ff` rule at "ci-hygiene step 8", but grep finds no `no-ff` in today's skills/ci-hygiene/SKILL.md.
- **The rule is still needed for combined PRs: holds.** Open #3458 (branch combine-g1r) has no "batch" in its body, which suggests it is not a batch integration PR. So `is_integration_pr` (merge.py:7876) probably does not exempt it, and the first-parent rule still matters.
- **The fix can land as written: fails.** #3231 is OPEN and CONFLICTING, last touched Nov 14.
  - The diff edits `lane_lint` near line 2695; on main it now sits at merge.py:4189.
  - The diff renames `LANE_SESSION` to `SESSION_URL`, but main has a new use of `LANE_SESSION` at merge.py:3385. The task does not need that rename.

**What changed since Nov 14**
- The incident's actor, triage's merge-main builder, has no role on main. Main is now merged in by lane-lint's own push and by the merge tool's heal commits. Neither carries a session trailer, so neither would trip the check.
- The `ready-pr-push` guard (hooks/guard.py:284, Nov 23) refuses a push to a ready PR's branch while its CI run is running, queued or green. A second session pushing to a draft PR is still allowed. That is the gap left.

**Simpler route**
- Check at push time in hooks/guard.py, reusing the PR read that `ready-pr-push` already does.
- Compare the session link in the PR's body (`LANE_SESSION`, which the existing cross-PR check `cross_measure` already uses) with the session that is pushing.
- This stops the act before it lands and needs no commit trailers.
- Costs:
  - It needs exemptions for lane-lint's main-merge push and the merge tool's heal commits.
  - It needs the pushing session's id, which hooks may read from `CLAUDE_CODE_SESSION_ID`. I have not checked that.

**Gaps in the plan**
- It does not name or measure the loss of the trailer.
- It has no rebase onto today's main.
- It does not re-check the owner's open complaint about item 788 (Nov 13: "this check as it is isnt built right").
- The rename is unneeded work.

**Recommendation:** drop #3231 as built and send the step back to the owner. Options: rebuild it as a push-time guard keyed on the PR's session link, or bring back the commit trailer first and then rebuild this check on today's main.


## What claude-settings delivers to each repo (Opus audit, 19:13 CST 2026-11-24)

I checked all five repos. Everything installed under `~/.claude` reaches every repo on this Mac on its own: rules, hooks, guards, bin tools, skills and the merge tool. The gaps are files and settings a repo must hold itself. Four of them cause most of the repeat gripes. Cloud sessions are separate: each cloud environment needs the setup script pasted by hand.

**Done**
- OTHER: read-only audit of claude-settings main at 9922454362 and the main and `roadmap` branches of home, degen, banchi, mailaudit and ios-adblock. I ran the read-only layout, copies and hooks checks. I wrote nothing.

| Capability | How it reaches a repo | How it could become AUTO (cost; risk) | Gap |
|---|---|---|---|
| Rules, glossary, agents, output style | AUTO here: `install.sh:8-14` links `~/.claude` to `claude-settings-live` (on `stable`, 13 commits behind main by design). Cloud: paste once per environment (`README.md:66-94`) | — | Which cloud environments have it: unverified |
| Hooks and guards (12 events), report guards, model caps, CI wake | AUTO. The hooks check says the live hooks match the clone | — | They read the per-repo files below |
| bin tools (`verdict`, `sim-lease`, `mail`, `red-run`, `now-central`) | AUTO. `MAILBOX_REPO` is set in `settings.json` env | — | none |
| Merge tool | AUTO. With no `stamp.json` it uses defaults (`merge.py:2999-3002`). The default `"protection"` stops a repo with no branch protection (`merge.py:1726`) | Already the pattern to copy | All 5 have `.github/stamp.json` |
| Record number claim | PER-REPO FILE: the `kinds` in `stamp.json` (`merge.py:2324`, `:5989`) | None: the kinds are repo-specific | All 5 set kinds |
| Ready checks (`cheap-lints`, lane lint) | PER-REPO FILE: `merge.readyChecks` (`bin/cheap-lints:2,14`). Missing means "unknown", exit 2 | Fix in the reader: a default list, or a plain "none configured" line. Writes nothing in other repos | Missing in home, degen, banchi, mailaudit |
| CI-off flag | PER-REPO FILE: `requiredChecks "none"` | CI wake and the ready guard read it from `origin/<default>`, like `base_config`. One `git show`, no write | The Stop hook ignores it (gripe at line 231) |
| Layout: records, debts, notes | PER-REPO FILE: `.claude/layout-extras.json` with `rolled-out` (`lint/layout.json:3`), plus folders made by hand | Folders mean a write in the other repo | All 5 rolled out. 3 fail the layout check |
| Caution level | PER-REPO FILE: `visibility` or `caution` in extras. Missing means "unknown" (`lint/layout.py:610-617`) | Session start reads visibility from GitHub: 1 `gh` call per session, no write | ios-adblock conflict (see Deviations) |
| Waiting page | SKILL-RUN `/waiting-page`, plus an extras entry with role `waiting-page` (`layout.py:462`) | None: a page is a published artifact | ios-adblock has none |
| Page freshness stamp | `roadmap/data/meta/page-built.json` on the record branch, or a local stamp in `.git` (`stale_pages.py:77-83`) | Print "unknown: no stamp" instead of nothing. Reader side, no write | No child has `page-built.json`. Mailaudit has no stamp at all, so its check is silent |
| Page writer | PER-REPO FILE: the `page-writer` key in extras (`layout.py:529`) | Read it from the roster | Only claude-settings has it |
| Roster of standing sessions | SKILL-RUN `/project-ops`, then paste `templates/roster.md` by hand under `## Standing sessions` (`hooks/own_session.py:207`) | `scaffold.py` writes that section; the template `CLAUDE.md.tmpl:1` has no roster heading today. Back-filling needs a triage push per repo (rule `roadmap-one-writer`, the one writer of the record branch) | 0 of 5 match |
| Record branch, roadmap block | SKILL-RUN `/project-ops` (`scaffold.py`), then `/roadmap` | — | All 5 have a `roadmap` branch |
| PR template | SKILL-RUN `/project-ops` step 7 copies it (`skills/project-ops/SKILL.md:62-67`) | `merge --ready` warns when the PR body lacks the two lines, or an org-wide `.github` default template (unverified) | Missing in home, degen, banchi, mailaudit |
| Plain-English map | PER-REPO FILE `map.config.json`, plus SKILL-RUN `/plain-english-map`. The skill refuses to start with no config (`SKILL.md:10-11`) | A start-up step that writes the config; a write in the other repo | Only banchi has one (format 6, current) |
| Shared CI actions | PER-REPO FILE: workflows, set up with `/ci-hygiene` | `@stable` already follows main. `ci-hygiene/SKILL.md:285` still says `@<full-sha>` | Frozen SHA pins (per-repo lines) |
| code-check, shoot | `.code-check.json` (`code_check.py:21`), `.claude/shoot.json` | — | home and mailaudit lack `.code-check.json` |
| main-ref and pre-commit git hooks | MANUAL per clone (`githooks/main-ref/install.sh:2-5`) | Session start arms it: 1 copy per clone. Risk: a write into another repo's `.git`, and into banchi's own hooks folder | Missing: claude-settings, home, mailaudit. Out of date: degen, banchi, ios-adblock |
| Compliance scorecard | SKILL-RUN `/compliance-check` writes `docs/health/compliance.md` | Stays a run by design | home has none. The others date from Nov 12 to Nov 22 |
| Session roles in the desktop app | MANUAL: `CS_SESSION_ROLE` in the app environment, or `bin/claude-role` (gripe at line 87) | — | Set per app environment, not per repo |

**Per repo**
- **home:** no PR template, no `readyChecks`, no map, no scorecard, no `.code-check.json`, no `page-writer` key.
  - Its roster heading reads `## Standing threads (roster)`, which the roster reader does not match.
  - Layout check fails on `docs/explore/`. `tools/duo-fold.sh` is a near copy of `bin/duo-fold` (0.9 match).
  - Frozen pins: ci-done-comment and zizmor at `bedbce7b5c` (Nov 13), lint at `1cc47f015b` (Oct 29), ios-ship at `eaaf66e0d2` (Nov 9).
  - main-ref hook missing.
- **degen:** no PR template, no `readyChecks`, no roster, no `page-writer`, no map. Scorecard from Nov 12.
  - Layout check fails on `models/` and `transfer/`. `scripts/duo-fold.sh` is a near copy of `bin/duo-fold` (0.87).
  - Lint pinned at `635b37b11d` (Nov 4). main-ref hook out of date.
  - The checkout is 2 commits behind with 8 dirty files. Its extras and stamp files still match main.
- **banchi:** no PR template, no `readyChecks`, no roster, no `page-writer`. The map is current. Layout and copies checks pass. main-ref hook out of date.
- **mailaudit:** no PR template, no `readyChecks`, no roster, no `page-writer`, no map, no `.code-check.json`.
  - ios-ship pinned at `eaaf66e0d2`. main-ref hook missing.
  - No page stamp, so whether its page is stale is unknown.
- **ios-adblock:** PR template matches the shared one. No roster, no waiting page, no map.
  - Layout check fails on `open-inline/`.
  - All actions pinned at `183ede0dd9` (Nov 15). Its own `pin-bump.yml` runs by hand only. main-ref hook out of date.

**Top 5 to make automatic** (ranked by gripe cases in `/Users/shivinate/Developer/claude-settings-gripes.md`)
1. **Read the CI-off flag.** Lines 231 (over 10 cases in degen and ios-adblock, about 40 Stop blocks on one degen PR), 139, 140 (home) and 189. Fix in claude-settings by reading `stamp.json` from origin; nothing written in other repos.
2. **Page writer and roster.** Lines 88 (degen), 193 to 195 (home). `scaffold.py` should write the `## Standing sessions` section. Each existing repo still needs one triage push.
3. **Default ready checks.** Line 215 (degen; banchi, where two CI reds slipped past). Fix in the reader only.
4. **PR template.** Lines 166 (banchi) and 184. The merge tool could check the PR body, or an org-wide template could cover every repo. 4 repos lack it.
5. **Page freshness stamp.** Line 53 (home pages 9 days stale, degen stale within 15 minutes). The check should print "unknown" rather than nothing. Writing the stamp at each publish is a triage write in the other repo.

**Deviations**
- ios-adblock's extras file says `"public"`. Its `pin-bump.yml` cites the private-repos-no-CI decision, and gripes 189 and 231 call it private. If it is private, the caution level printed at session start is wrong. I did not check, because I made no `gh` calls.
- Also unchecked without `gh`: whether the hold labels `held`, `parked`, `replaced` and the `batch` label exist (`merge.py:6910-6911`), each repo's branch protection, and which cloud environments have the setup script.
- Whether code-check needs `.code-check.json`, and whether GitHub honours an org-wide PR template, are also unchecked.
- The layout and copies checks read each checkout, not `origin/main`. Degen's checkout is behind; ios-adblock's checkout matches main.

**Next**
- Items 1 and 3 change only claude-settings and write nothing in other repos, so they can go first. Items 2 and 5 also need a write in each repo's `roadmap` branch, which needs your grant.


## Per-repo data, 13 other shivinate7 repos (Haiku sweep, 19:40 CST 2026-11-24)

Six of 13 repos have a CLAUDE.md, and two (q_max, joyous) have an `origin/roadmap` branch. No script name matches a file in claude-settings `bin` or `hooks`.

Done:

**q_max** (/Users/shivinate/Developer/q_max)
1. CLAUDE.md: 182 lines. No claude-settings or shared-rules reference. No roster or standing-sessions section.
2. stamp.json: kinds has one "decision" entry (docs/decisions, prefix D, line 11). merge.requiredChecks: gate, tiers, specimen, repo-checks (line 6). layout-extras.json: absent. settings.json keys: hooks, ultracode.
3. PR template: absent. Workflows: 4 .yml. Refs: gate.yml:422 ste-lint@21fc00a0c8888077057ac6c2e143227681815c6c; gate.yml:434 and stamp.yml:34 stamp@ef49ddeabee11e3f6d1ddb20091926dfc3c9bc47.
4. roadmap branch: origin/roadmap present.
5. Language: TypeScript (397 .ts, 125 .tsx). Purpose (README.md:3): cost analysis tool. [Redacted: client name.]
6. Script name matches: none.

**inbox-engine** (/Users/shivinate/Developer/inbox-engine)
1. CLAUDE.md: 9 lines. No claude-settings or shared-rules reference. No roster section.
2. stamp.json, layout-extras.json, settings.json: all absent.
3. PR template: absent. Workflows: 0.
4. roadmap branch: none.
5. Language: none in code (5 .md, 1 .gitignore). Purpose (README.md:3): personal mail sorter for one Gmail and one Outlook.com account. No code yet (README.md:5).
6. Script name matches: none.

**tile-windows** (/Users/shivinate/Developer/tile-windows)
1. CLAUDE.md: absent.
2. stamp.json, layout-extras.json, settings.json: all absent.
3. PR template: absent. Workflows: 0.
4. roadmap branch: none.
5. Language: PowerShell (31 .ps1), HTML (16). Purpose (README.md:3): snaps open windows into a per-monitor grid, saved as scenes.
6. Script name matches: none.

**adblock-lists** (/Users/shivinate/Developer/adblock-lists)
1. CLAUDE.md: absent.
2. stamp.json, layout-extras.json, settings.json: all absent.
3. PR template: absent. Workflows: 0.
4. roadmap branch: none.
5. Language: none in code (README.md only). Purpose (README.md:2): built Safari content-blocker lists, published by CI.
6. Script name matches: none.

**session-mailbox** (/Users/shivinate/Developer/session-mailbox)
1. CLAUDE.md: absent.
2. stamp.json, layout-extras.json, settings.json: all absent.
3. PR template: absent. Workflows: 0.
4. roadmap branch: none.
5. Language: Markdown only (35 .md). Purpose: unknown (no README).
6. Script name matches: none.

**joyous** (/Users/shivinate/Developer/joyous)
1. CLAUDE.md: 58 lines. References claude-settings at line 29 (record `standing-merge-grant`). No shared-rules reference. No roster section; has a "Merge grant" section (line 26).
2. stamp.json: kinds is an empty list (line 3). merge.requiredChecks: "none" (line 6). layout-extras.json keys: kinds (src, tests, public, scripts, migrations, archive, each mapped to its same-named folder), kind: "web", visibility: "private", rolled-out: true. settings.json: absent.
3. PR template: .github/pull_request_template.md. Workflows: 2 (links.yml, checks.yml). Refs: links.yml:19 readme-links@59bff081c1eb44b99af16016a2a7de93174e2cce; checks.yml: code-check@59bff081c1eb44b99af16016a2a7de93174e2cce (73), zizmor@302a6223ae582de976bf7bc77ab62ee1f65c913b (79), ste-lint@d70ebd14d8e6dbff5e248cf3e4b1e21250228d64 (82), claude-md-cites@b600c126d55c1ba53a3d9d3550e5108fc0e3142f (88), silent-undo@183ede0dd99216f3091cc7563034fa9921814419 (92), playwright-setup@59bff081c1eb44b99af16016a2a7de93174e2cce (123), mutation-report@a781a86c3c693c9fe4d1ea7d30cdbde9d8ca92c6 (164), all-jobs-passed@59bff081c1eb44b99af16016a2a7de93174e2cce (174), ci-done-comment@59bff081c1eb44b99af16016a2a7de93174e2cce (190).
4. roadmap branch: origin/roadmap present.
5. Language: TypeScript (58 .ts), Astro (27 .astro). Purpose (README.md:3): public site and school owner assistant. [Redacted: business name and city.]
6. Script name matches: none.

**advisor** (/Users/shivinate/Developer/advisor)
1. CLAUDE.md: 5 lines, titled "# Moved". References claude-settings at line 4: the roadmap record now lives on claude-settings' `roadmap` branch. No roster section.
2. stamp.json, layout-extras.json: absent. settings.json keys: disableAllHooks, model.
3. PR template: absent. Workflows: 0.
4. roadmap branch: none.
5. Language: JSON (104 .json), Markdown (35), one .py. Purpose: unknown (no README).
6. Script name matches: none.

**home-archive** (/Users/shivinate/Developer/home-archive)
1. CLAUDE.md: 9 lines. No claude-settings or shared-rules reference. No roster section.
2. stamp.json, layout-extras.json, settings.json: all absent.
3. PR template: absent. Workflows: 0.
4. roadmap branch: none.
5. Language: Markdown (36 .md), JSON (8), YAML (6), two .py. Purpose (README.md:3): owner's home network and Home Assistant setup.
6. Script name matches: none.

**[redacted: client repo]** (/Users/shivinate/Developer/[redacted: client repo])
1. CLAUDE.md: absent.
2. stamp.json, layout-extras.json, settings.json: all absent.
3. PR template: absent. Workflows: 0.
4. roadmap branch: none.
5. Language: unknown (no tracked files). Purpose: unknown (no README).
6. Script name matches: none.

**mailaudit-data** (/Users/shivinate/Developer/mailaudit-data)
1. CLAUDE.md: absent.
2. stamp.json, layout-extras.json, settings.json: all absent.
3. PR template: absent. Workflows: 1 (backup-watchdog.yml). claude-settings refs: none.
4. roadmap branch: none.
5. Language: none in code (8 .jpg, 1 .yml, 1 .md tracked). Purpose: unknown; README.md:1 is a title only, "mailaudit-photos".
6. Script name matches: none.

**frag-head-beta** (/Users/shivinate/Developer/frag-head-beta)
1. CLAUDE.md: 139 lines. No claude-settings or shared-rules reference. No roster section.
2. stamp.json, layout-extras.json, settings.json: all absent.
3. PR template: absent. Workflows: 1 (ci.yml). claude-settings refs: none.
4. roadmap branch: none.
5. Language: TypeScript (72 .ts, 40 .tsx). Purpose (README.md:5): Sillage, a review-first fragrance app.
6. Script name matches: none.

**rea** (/Users/shivinate/Developer/rea)
1. CLAUDE.md: absent. AGENTS.md is present, with no claude-settings or roster reference.
2. stamp.json, layout-extras.json, settings.json: all absent.
3. PR template: .github/pull_request_template.md. Workflows: 17 .yml. claude-settings refs: none.
4. roadmap branch: none.
5. Language: TypeScript (1922 .ts), .mjs (252). Purpose (README.md:7): one MCP for reverse engineering across binaries, apps and runtime behavior.
6. Script name matches: none. bridge/native/test_rea_lldb_tracer.py has a test_ name that is not in the lists.

**note-scrape** (/Users/shivinate/Developer/note-scrape)
1. CLAUDE.md: absent.
2. stamp.json, layout-extras.json, settings.json: all absent.
3. PR template: absent. Workflows: 0.
4. roadmap branch: none.
5. Language: Markdown only (2 .md). Purpose: unknown (no README).
6. Script name matches: none.

Deviations:
- requiredChecks sits under `merge` (q_max stamp.json:6, joyous stamp.json:6), not at top level. merge.readyChecks is absent in both.
- rea has AGENTS.md, not CLAUDE.md.
- mailaudit-data's README title does not match its repo name.
- [redacted: client repo] has no tracked files.

Input Needed: none.

Next: none.


## Per-repo data, 5 adopting repos (Haiku sweep, 19:42 CST 2026-11-24)

Done: all five repos read, nothing written. Values as found, one block per repo.

**home** (/Users/shivinate/Developer/home)
1. stamp.json: top keys defaultBranch, kinds, merge. kinds = []. merge = {method merge, deadlineMinutes 65, requiredChecks "none"}. No top-level requiredChecks. No merge.readyChecks.
2. layout-extras.json: visibility "private", rolled-out true. caution absent, page-writer absent. Other keys: kinds, shared-resources, waiting-page, roadmap, artifacts.
3. CLAUDE.md: 60 lines. Standing-roles entries under "## Merging" (L31, L34, L40-42). The roster itself is in claude.ai project instructions (L31), not in the repo. Repeats: none (130 sentences, none at 0.80 similarity or above). L31 cites `rule:roles-sonnet-is-the-ceiling` in backticks. That is a cite, not an anchor.
4. PR template: absent.
5. Workflows: checks.yml raw fetch at sha 1cc47f01… (/lint, L72). uses @stable: ste-lint (L79), claude-md-cites (L81), mutation-report (L163), all-jobs-passed (L185). uses at sha bedbce7b…: zizmor (L177), ci-done-comment (L200). testflight.yml raw fetch at sha eaaf66e0… (bin/ios-ship, L135). Self-contained: asc-certs.yml, screen-check.yml.
6. Copies: none.
7. .code-check.json absent. .claude/shoot.json present, no claude-settings mention. map.config.json absent. .claude/settings.json keys: hooks.

**degen** (/Users/shivinate/Developer/degen)
1. stamp.json: top keys defaultBranch "main", regenerate "make gen", kinds (one entry, id decision, folder docs/decisions), cite, merge = {method merge, requiredChecks "none", deadlineMinutes 95, afterMerge [], deleteBranch true}. No top-level requiredChecks. No readyChecks.
2. layout-extras.json: visibility "private", rolled-out true. caution absent, page-writer absent. Other keys: kinds, shared-resources, artifacts.
3. CLAUDE.md: 52 lines. Roster-type entries under "## Merging" (L7-8, batch runner) and "## Sessions" (L10; entries L12, L13). Repeat: L7 contains "A record that files an owner ruling also needs that read." verbatim from claude-settings CLAUDE.md L14 (similarity 1.0). L7's first sentence restates the same rule in reworded form (below 0.80 similarity).
4. PR template: absent.
5. Workflows: checks.yml raw fetch at sha 635b37b1… (/lint, L237). uses @stable: push-skip (L48), ste-lint (L225), stamp (L243), code-check (L308), playwright-setup (L440), mutation-report (L506), claude-md-cites (L523), all-jobs-passed (L533), ci-done-comment (L547). links.yml: readme-links@stable (L21). nightly.yml: ci-alarm@stable (L19). testflight.yml raw fetch of bin/ios-ship from $IOS_SHIP_SHA (L61). IOS_SHIP_SHA is set to fccff95e6d96609c43e96266e9c9ee6ee3d7da42 in the workflow env (L56), not a repo variable. Self-contained: addon-image.yml, milestone.yml, native-record-reread.yml, phone.yml.
6. Copies: tests/scripts/test_notes_union_merge.py <-> lint/test_notes_union_merge.py.
7. .code-check.json present, no claude-settings mention. .claude/shoot.json present, no mention. map.config.json absent. .claude/settings.json keys: hooks.

**banchi** (/Users/shivinate/Developer/banchi)
1. stamp.json: top keys format "heading", defaultBranch "main", regenerate, slugRegex, cite, unclaimed, walk. kinds ids: decision, debt, code. merge = {method merge, requiredChecks ["all-jobs-passed"], deadlineMinutes 65, afterMerge [primary_sync.py], deleteBranch true}. No top-level requiredChecks. No readyChecks.
2. layout-extras.json: visibility "public", rolled-out true. caution absent, page-writer absent. Other keys: kinds, waiting-page, artifacts.
3. CLAUDE.md: 172 lines. No roster or standing-sessions section. Nearest are "## Working agreement" (L129) and L118-119, which cite parent decisions standing-merge-grant and session-tiers. Repeats: none (136 sentences, none at 0.80 or above; no rule anchors).
4. PR template: absent.
5. Workflows: checks.yml uses @stable: ci-alarm (L321, inside the step at L319-321 that has `if: false` at L320, so disabled), all-jobs-passed (L369), stamp (L411), claude-md-cites (L419), ste-lint (L421), code-check (L457), mutation-report (L523), ci-done-comment (L878). L326 is a runner cache path (`_actions/shivinate7/claude-settings`), not a fetch. demo.yml: playwright-setup@stable (L160). readme-links.yml: readme-links@stable (L25). Self-contained: dropped-start-alarm.yml, mac.yml.
6. Copies: scripts/ste/ste_lint.py <-> lint/ste_lint.py; scripts/ste/LICENSE-ste_lint <-> lint/LICENSE-ste_lint.
7. .code-check.json present, no mention. .claude/shoot.json present, no mention. map.config.json present, no mention. .claude/settings.json keys: _comment, permissions, autoMemoryEnabled, _autoMemory_note, _permissions_allow_note, _PreToolUse_opsec_note, _PreToolUse_decision_context_note, _PostToolUse_typecheck_note, _SessionStart_worktree_note, _PreToolUse_guard_shell_note, _WorktreeCreate_note, hooks, _SessionEnd_teardown_note, _WorktreeRemove_teardown_note.

**mailaudit** (/Users/shivinate/Developer/mailaudit)
1. stamp.json: top keys defaultBranch "main", kinds [], merge = {method merge, requiredChecks ["all-jobs-passed"], deadlineMinutes 95}. No top-level requiredChecks. No readyChecks.
2. layout-extras.json: visibility "public", rolled-out true. caution absent, page-writer absent. Other keys: kinds, waiting-page, artifacts.
3. CLAUDE.md: 95 lines. Standing-session entries under "## Process" (L52): orchestrator-may-merge (L59), session-tiers-adopted (L60), usage-pause-at-93 (L61, lapsed). No roster section. Repeats: none (49 sentences, none at 0.80 or above). Neither id appears in claude-settings CLAUDE.md.
4. PR template: absent.
5. Workflows: checks.yml uses @stable: ste-lint (L404), claude-md-cites (L405), mutation-report (L473), all-jobs-passed (L486), ci-done-comment (L502). ci-alarm.yml: ci-alarm@stable (L29). duo-ui.yml: ci-done-comment@stable (L361). testflight.yml raw fetch of bin/ios-ship at sha eaaf66e0… (L110). Self-contained: milestone.yml, screen-check.yml.
6. Copies: none.
7. .code-check.json absent. .claude/shoot.json present, no mention. map.config.json absent. .claude/settings.json absent.

**ios-adblock** (/Users/shivinate/Developer/ios-adblock)
1. stamp.json: top keys defaultBranch "main", kinds [], merge = {method squash, deadlineMinutes 65, requiredChecks "none", deleteBranch true, readyChecks ["Version bump check"]}. No top-level requiredChecks.
2. layout-extras.json: visibility "public", rolled-out true, kind "ios". caution absent, page-writer absent. Other keys: kinds.
3. CLAUDE.md: 9 lines. No roster. One section, "## Merges" (L3), with one entry at L4 that cites record standing-merge-grant. Repeats: none.
4. PR template: present, one file, .github/pull_request_template.md (943 bytes). The uppercase name resolves to the same file on this case-insensitive disk. Differs from claude-settings/.github/pull_request_template.md (1075 bytes) per diff -q.
5. Workflows: checks.yml checks out claude-settings at sha 183ede0d… (repository L116, ref L117, path .claude-settings, run .claude-settings/bin/verdict at L132). uses at sha 183ede0d…: zizmor (L167), code-check (L194), claude-md-cites (L199), mutation-report (L224), all-jobs-passed (L234), ci-alarm (L243), ci-done-comment (L263). doc-links.yml: readme-links@183ede0d… (L15). export-lists.yml and pin-bump.yml: self-contained (claude-settings appears only in comments).
6. Copies: none.
7. .code-check.json present, no mention. .claude/shoot.json absent. map.config.json absent. .claude/settings.json absent.

**Deviations**
- /Users/shivinate/Developer/claude-settings/templates/ does not exist, so item 6 has no templates match.
- The copy scan skipped .git, .claude/worktrees, .build, node_modules, repositories and .scratch*. It kept extensionless names. Third-party .venv files that share names (rich/layout.py, urllib3 probe.py in degen and banchi) were excluded as vendored code, not copies.
- The repeat check is sentence-level at 0.80 similarity or above, against the 238 sentences of claude-settings CLAUDE.md.

Input Needed: none.


## Prior work for the 9 gripes added after the 17:12 dedup (Haiku REST scan, 21:23 CST 2026-11-24)

Open fix PRs exist for gripe 1 (#3861) and gripe 2 (#3874). Gripes 3, 4, 5, 6 and 8 have partial prior work. Gripes 7 and 9 have none that fits, and the exact checks the gripes ask for are not on main.

Done
1. Merge tool, gh hint text breaks JSON read
- #3861 A successful gh read is parsed from stdout alone | open (REST) | not merged. Branch gh-read-stdout-only (not linked to the PR).
- main: no hint or "Extra data" handling in merge/ or hooks/guard_merge.py. The gripe's PR 959 is in the degen repo.
2. Changed signature reaches fake tests
- #3874 A check that test stand-ins accept the calls the product makes | open (REST) | not merged. Branch standin-signature-lint.
- #3861 also changes sh() (merge/merge.py:462, per the gripe text). Fakes on main: merge/test_merge.py:624, merge/test_lane_lint.py:6574.
- Related: #3871 Lane lint runs the cheap suites a repo lists | open.
3. No named reader for false-alarm claims
- #3842 Guard outcome claims: count a guard's wrong refusals | merged 2026-11-24.
- Named reader on main: docs/decisions/cull-guard-wrong-refusals.md:26, `lint/guard_log_report.py --outcomes`, read by hand at each cull. hooks/daily_note.py has no outcome read.
4. No guard refuses writes by a read-only role
- #3079 Refuse a shell write from a read-only agent | merged 2026-11-13.
- Main: hooks/guard.py:2357 (rule readonly-shell-write), :6438 (check). The rule exempts the agent's own scratchpad. Whether the gripe's scratch writes were inside it is unknown.
- READ_ONLY (hooks/agent_brief.py:34) has no "planner" role.
5. Nothing checks a handoff rewrite after compaction
- None found for the "old handoff plus transcript equals new" check.
- Nearest: #3840 Handoff checks in one record; size limit, whole-read clearing, agent-rewrite flag | merged 2026-11-24. Main: docs/decisions/precompact-handoff.md:72.
- #3362 After a compaction, refuse writes and replies until an Audit: agent has run | merged 2026-11-16.
6. Red run labels Swift Testing failures "crash"
- Main: hooks/mutate_shared.py:599 (XCTest regex), :759 (classify_run), :767 (check). "Expectation failed" is nowhere on origin/main.
- #3813 Red tests: tracked symlinks in tree export, XCTest and build labels | merged 2026-11-23. XCTest only.
7. Plan outside git keeps superseded text
- None found. Searched PR titles and bodies for superseded, stale and plan-outside-git. origin/main has no role-definitions plan file.
- Related rule: speak-rewrite-superseded-in-place, judged by hooks/prose_judge.py:33-39 on Edit and Write. Whether it reaches files outside a repo is unknown.
8. Times typed into inbox lines from memory
- #2258 Read times from one helper, never from memory | merged 2026-11-10.
- #2264 Name now-central in the time-check refusals | merged 2026-11-11.
- #3609 Report guard flags a bare id, a UTC time and a contradiction | merged 2026-11-17.
- Main: hooks/guard_merge.py:3595, :3671; hooks/local_time.py:409; hooks/precompact_handoff_prompt.md:6.
- The rule name style-time-central-24h is not on origin/main. No check ties inbox lines to now-central output.
9. Agents in a worktree refused sim-test (gripe at line 235)
- None found. Searches "sim-test refused" and "worktree sim-test" returned nothing.
- Nearest merged: #1022 (sim-test one lock per Mac, guard refuses raw boots, 2026-11-02); #3704 (reuse of a booted simulator takes its lease, 2026-11-21).
- Main: hooks/guard.py:541-555 and :6929-6943 name sim-test as the remedy. bin/sim-test and bin/sim-lease contain no "worktree" text.

Deviations
- Gripe 9 is at line 235. Line 234 is the number-claim gripe.
- gh search hit its rate limit, so PR titles came from gh api pulls (3,876 PRs). Bodies were searched with gh search where quota allowed.
- REST shows draft=true on several merged PRs (#3079, #2258, #2264, #3062). Reported as read.
- Possible false alarm: readonly-shell-write refused a read-only command that contained 2>&1. guard-outcome was not run.

Input Needed
- For gripe 4: should a read-only role's scratchpad writes count as the gap?

Next
- Branch and PR content for archive/handoff-audit-after-compact, archive/handoff-agent-write*, archive/handoff-guard-false-alarm-cull and gh-read-stdout-only is unverified. Names only.
