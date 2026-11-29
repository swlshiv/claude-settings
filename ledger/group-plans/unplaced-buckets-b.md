Counts: unsure 13, open 79, closed 17, dropped 43 (total 152 gripe lines; sheet lines 322-475, `sN` = sheet line 320+N). Sorted 21:43 CST against origin/main 3af1183947 and REST PR states.

Format: title | bucket | evidence | lane or the fact that would settle it. The section holds 152 gripe lines (not about 87) plus one note line (sheet line 364, the tier-tag note), which is not a gripe and is left out. Dropped lines that say "Duplicate of" name the other sheet line by title or id; "Not claude-settings" lines are bucketed dropped because the fix belongs in another repo.

## UNSURE (one named fact settles each)
**[Needs plan] Haiku test-author rm -rf on scratchpad folders it had not made (22:40 Nov 25)** (s5) | unsure | Rule scratchpad-owner (hooks/guard.py:371; PRs 3801, 3816, 3822 merged) refuses rm or mv of another agent's file or folder, yet this incident came after those merged. | Fact: did the removed folders have a recorded writer agent in the scratchpad-owner record (if none, the rule cannot see them)?
**A platform-only test case reaches review without ever running** (s25) | unsure | PR 3881 (draft PR runs one macOS leg), PR 3893 (platform skip row), PR 3753 (unguarded POSIX-only call fails) merged; the Windows line-end case (PR 3849) has no Windows draft leg found. | Fact: does a draft run now start any Windows job for a change to a Windows-tested file?
**T2 piped or chained merge-tool output** (s48) | unsure | Rule verdict-pipe covers `verdict ... pipe x` (decision verdict-pipe-refused); PR 3905 merged and PR 3989 closed unmerged. No rule on a bare merge-tool pipe found.|Fact: is `python3 merge/merge.py N --confirm | tail` refused on main?
**T2 precompact-handoff two fractions** (s54) | unsure | PR 3840 rewrote the handoff checks; docs/decisions/precompact-handoff.md items 2 and the flag note read consistent at a glance. | Fact: does the record still name two different fractions (read items 1, 2 and the table side by side)?
**T2 session folder moves with no act** (s57) | unsure | PR 3880, 3896, 3898 report a gone folder but do not stop a move. | Fact: does any session folder still move with no owner act after PR 3896?
**T5 box-served install ruling to file** (s92) | unsure | docs/decisions/ios-mac-install-first.md files the ruling for Degen only (2026-11-08 17:09 CST); the other apps install from the Mac first. | Fact: did the owner say "every app" in words beyond that file (the gripe's source)?
**Nothing acts on a red main** (s98) | unsure | PRs 3868 and 3870 (shared red-main judge for the CI alarm) merged; watchers on hold not read. | Fact: does the CI alarm still pass silently on a red main that is on hold?
**`lint/test_wait_pid.py` red on main on this Mac** (s115) | unsure | PR 3946 (macOS-hidden environment reads unknown) and PR 4014 merged. | Fact: does `lint/test_wait_pid.py` pass on this Mac now (run once)?
**Silent-undo check calls a superset rewrite a drop** (s119) | unsure | lint/check_silent_undo.py `rewritten` (line 308) treats a line 0.9 alike in the same hunk as a rewrite. | Fact: is Banchi PR 1128's `docs/map/app-tests.md` hunk flagged by the check on main?
**`stall_watch` names finished agents as running** (s121) | unsure | hooks/stall_watch.py:945 closes a job on a terminal task-notification; PR 3941 narrowed waiting notices. | Fact: did the five agents' transcripts hold a terminal notification (if none, no end event exists to read)?
**`readonly-shell-write` refuses a read-only loop for `2>&1`** (s125) | unsure | hooks/guard_readonly.py line 113 says a descriptor duplicate `2>&1` writes nothing; docs/notes/readonly-reviewer-probe-refused.md says the command was not recorded. | Fact: the exact refused loop text (never recorded)
**A debt's Retire check that is a whole suite cannot close under load** (s134) | unsure | No debt `agent-session-tools` in docs/debts on origin/main; decision debt-close-runs-retire. | Fact: did PR 3977 merge with the debt retired, and does the 1800 s cap still apply to a whole-suite Retire?
**Past-ruling guard matches by text likeness** (s138) | unsure | PR 3897 (may be stale, shows how to ask anyway) and PR 3990 (only rulings that share words) merged. | Fact: does the guard now accept a `Based on` line naming a ruling the question does not touch?

## OPEN (still real; lane named)
**[Needs plan] Kill rules still allow machine-wide kill by os.system, here-string, echo to sh, parallel, script, variable, bash -c with substitution** (s6) | open | PR 4000 (merged) covers only shell wrappers. hooks/guard_kill.py has no os.system handling (git grep on origin/main); the sheet's own note says no test covers the other forms. | guard split (hooks/guard_kill.py)
**No named reader for false-alarm claims in guard.log** (s9) | open | lint/guard_log_report.py `--outcomes` is a hand run; hooks/daily_note.py reads guard.log but git grep finds no outcome or claim read there. docs/notes/guard-outcome-claims-unchecked.md still says none. | lane worker (checks)
**A rule in a brief, record or handoff needs no owner quote** (s10) | open | No "pick of <session>" tag check found in hooks/ or lint/ (git grep on origin/main). Owner 15:22 CST Nov 25 cases in the gripe. | Roles (records)
**`verdict merge --confirm` prints PASS when no PR merged** (s11) | open | merge/merge.py (~line 6036) prints "No pull request was merged." and then `return 0` on origin/main. | lane worker (merge tool)
**Lane narrowed an owner ruling's scope** (s12) | open | No brief check that quotes the owner's scope words found (git grep). | Roles (briefs, reviewer step)
**Brief numbers name no source or sample** (s13) | open | `step:brief-number-names-source` has no hit on origin/main. | Roles (briefs)
**Skill `ios-apps` one-build rule read as Mac-wide** (s21) | open | skills/ios-apps/SKILL.md:71 still says the rule "widens ... to every session on the Mac"; git grep finds no "does not block yours" line. | machine (simulators)
**A Duo keeps the last user's text size and fixture builds** (s22) | open | bin/sim-test has no text-size, theme or reduce-motion reset (git grep on origin/main). | machine (simulators)
**`cheap-lints` in an agent worktree uses this Mac's stable copy** (s24) | open | bin/cheap-lints `find_root()` (line 26) returns its own clone and reads stamp.json from the caller's top-level; it prints no tree. | lane worker (checks)
**The live-pin step made pinned worktrees in the Banchi repo** (s29) | open | No remote check before a live pin (git grep in hooks and bin); PRs 3796 and 3838 fix other pin faults. | machine (installs)
**[Needs plan] Pick that split local from cloud (21:50 Nov 25)** (s32) | open | No check for a "cloud only" / "local only" split found in hooks/ or lint/. Owner ruling 10:48 CST Nov 25 "Nothing may depend on one platform only". | Roles (questions)
**[Needs plan] Missed page saves (17:01 Nov 25)** (s34) | open | No Stop check on answers/*.at found (git grep hooks, lint, skills/waiting-page). | Roles (questions)
**[Needs plan] Opus speed audit result waited 7.5 h for the owner** (s35) | open | No check that flags an agent result an owner ask waited on; none found. | Roles (reports)
**config_watch calls an unbound guard function** (s37) | open | hooks/config_watch.py:695 calls `guard.set_log_session`; hooks/guard.py never defines it (only guard_core.py:2252), and guard.py:7741 calls guard_core. | guard split
**guard.REDIRECT_WORD resolves to guard_stream's regex** (s38) | open | Both hooks/guard.py:6750 and hooks/guard_stream.py:124 define REDIRECT_WORD; PR 4031 (rename) is open, not merged. | guard split
**duo-fold broken work folder** (s40) | open | bin/duo-fold has no re-clone repair; debt docs/debts/duo-fold-pin-bump-stale-clone.md exists. | machine (simulators)
**worktree-refuses-background** (s41) | open | Second case is background xcodebuild; PR 3991 changed only merge-tool commands. Plan with F29 hold. | lane worker (CI/merge/checks)
**red-run-push-gap** (s43) | open | PR 4036 (red-run push check reads pathspecs past redirections) is open, not merged. | guard split (PR 4036 in flight)
**T2 live pin falls behind silently** (s49) | open | No log line found for a held pin lock (git grep). | machine (installs)
**T2 session checkouts do not fast-forward** (s50) | open | PR 3838 refreshes the stable copy only; nothing for session checkouts found. | machine (installs)
**T2 verdict SKIP for Playwright file** (s51) | open | No Playwright case in bin/verdict or lint/test_verdict.py. | lane worker (checks)
**T2 red-run labels Swift Testing failures "crash"** (s52) | open | No Swift Testing handling in hooks/mutate_shared.py classify. | lane worker (checks)
**T2 export has no depth or size cap** (s53) | open | skills/waiting-page/test_export_page.py:128 DEEP is expected to be "a crash, not a verdict". | lane worker (waiting-page tool); overlaps K11
**T2 start_session from a non-git folder** (s55) | open | No handling found (git grep non-git, hooks and decisions). | Roles
**T2 outside-git plan keeps superseded text** (s59) | open | No check found. | Roles (records)
**T3 records-page-ready remedy exits 0** (s61) | open | Rule exists in hooks/guard.py:283; no change to its remedy found. | guard split
**T3 no check flags a contradicted grant sentence** (s62) | open | No such check found. | Roles (records)
**T4 prose judge refuses a dated owner quote** (s63) | open | No fix found in hooks/prose_judge.py or merge prose judge; PR 3925 (open) is a different change. | lane worker (merge tool)
**T4 spawn judge verdicts differ for one brief** (s64) | open | No fix found. | Roles (spawn judge)
**T4 red-run guard reads sed-pattern paths as test files** (s65) | open | PR 4036 (open) fixes redirections only. | guard split
**T4 spawn judge reads a consultant-file tidy as the waiting page** (s66) | open | No fix found. | Roles
**T4 test-author refused a docs/map edit** (s67) | open | agents/test-author.md has no docs/map allowance. | Roles (agents)
**T4 ready-mcp-mark-guard misses `make merge`** (s68) | open | No `make merge` handling in hooks/guard.py or guard_merge.py. | guard split
**T4 Drops-lines remedy collides with cite-by-id** (s69) | open | hooks/agent_brief.py:41 still names the Drops-lines trailer; sheet line drops-lines-trailer-at-push is a different guard. | guard split
**T4 sessions offer doable work instead of doing it** (s71) | open | No hit for the lethargy check. | Roles (roles, reports)
**T4 Stop guards refuse one gap per round** (s72) | open | PR 3840 merged one handoff record only. | Roles (reports)
**T4 past-ruling guard vs keep-going rule** (s73) | open | PR 3927 (consult before a pick) and PR 3990 changed neighbours, not the clash. | Roles (questions)
**T4 report-shape guard fires on a no-landing turn** (s74) | open | Sheet orders it after E7 in lint/report_guard.py. | Roles (reports)
**T4 sweep --confirm fails to delete a merged branch** (s75) | open | No reason message found in janitor/sweep.py. | machine (worktrees)
**T4 sim-test --help boots the Duo** (s76) | open | Overlaps N22; no fix found. | machine (simulators)
**T4 sim-lease cannot take a chosen Duo slot** (s77) | open | PR 3972 changed phone lookup only. | machine (simulators)
**T4 merge-tool prose judge flags cited lines** (s78) | open | PR 3914 (cited symbol's lines) merged; PR 3925 (name before path) open. | lane worker (merge tool; PR 3925 in flight)
**T4 stall-watch second check-in after draft/ready toggle** (s79) | open | Sheet orders it after R-ciw; PR 3963 (open) is a cancel line, a different change. | Roles (R-ciw)
**T4 no shared tool retires remote branches** (s80) | open | No hit in janitor (git grep). | machine (worktrees)
**T4 number-claim commit turns CI red two ways** (s82) | open | No fix found. | lane worker (CI)
**T4 agents in a worktree refused sim-test** (s83) | open | No fix found. | machine (simulators)
**T4 designers have no default push target** (s85) | open | agents/designer.md names none. | Roles (agents)
**T5 time guard flags a quoted UTC timestamp** (s87) | open | PR 3609 added the UTC-time flag; no quote exemption found. | Roles (reports)
**T5 ask-alone misnames a branch delete** (s88) | open | Overlaps G10 D; PR 4005 merged a different rule merge. | guard split
**T5 mail reminder repeats every prompt** (s89) | open | No fix found. | lane worker (checks)
**T5 ios-ship passes a dead build number** (s90) | open | bin/ios-ship:239 prints the build number with no liveness check. | machine (installs)
**T5 answered-needs-source refuses a progress line** (s93) | open | Sheet E7 holds the family; no fix found. | Roles (E7)
**T5 private-repos-no-ci and remote-branch notes need a records home** (s94) | open | Overlaps R-rul; no record for the remote-branch note found. | Roles (records)
**T5 guard refusals print the rule prefix twice** (s95) | open | PR 3611 changed reply refusals only. | guard split
**Permission laundering** (s97) | open | No check found. | Roles (guards)
**Ready-mark remedy names only `merge --ready`** (s99) | open | Overlaps R-ready-subagent and R-remedy; no fix found. | guard split
**handoff-checked-stamp does not count terminal reads** (s100) | open | PR 3962 (open) is the nearest change. | Roles (handoff; PR 3962)
**`merge N --ready --head SHA` refused by argparse** (s101) | open | No fix found. | lane worker (merge tool)
**CI wake log read lacks `--allow-escape-sequences`** (s102) | open | git grep finds no allow-escape-sequences in hooks. | lane worker (CI)
**Handoff premise "Checked never" reached the owner as a cited ruling** (s104) | open | No reply-time read of the Checked field found. | Roles (records, questions)
**Past-ruling check does not read messages to peers** (s105) | open | PR 3763 and PR 3990 touch other paths; no SendMessage read. | Roles (questions)
**`readonly-shell-write` refuses a fetcher's own output** (s108) | open | hooks/guard_readonly.py allows only the session scratchpad; no decision record exists for it. | guard split
**guard detached-launch refuses read-only gh api (quoted &)** (s110) | open | No fix found. | guard split
**"Type override" on refusals that block nothing** (s111) | open | No fix found. | guard split
**ready-mcp-mark-guard refuses `gh pr ready` on a PR with no draft run** (s112) | open | Rule at hooks/guard.py:292; no CI-off pass found. | guard split
**Reviewer worktree guard refused a Bash read naming `.github`** (s117) | open | No fix found. | guard split
**Feedback-inbox Stop check reads the session's own check-ins** (s118) | open | CronCreate is only a check-in tool in stall_watch; hooks/feedback_guard.py has no skip. | Roles (inbox)
**Refusal costs on one-line changes** (s120) | open | PR 3807 changed silent-write grep -v only; the commit-then-push chain and `-q` cases have no fix found. | guard split
**Rules and records move together counts a reflow as a change** (s123) | open | No reflow handling found in lint/compliance_probes.py. | lane worker (checks)
**No guard stops an agent making a ref it cannot remove** (s126) | open | No hit for probe refs; PR 3924 (open) is a different brief guard. | Roles (guards)
**Merge tool prose judge fires only at merge** (s127) | open | No prose judge in `--lane-lint` found (merge/merge.py PROSE_JUDGE_* only at merge). | lane worker (merge tool)
**Merge tool idle-lanes warning repeats** (s129) | open | PRs 3699 and 3702 (stale live file) are open drafts. | lane worker (merge tool)
**59 test files build a fixture repo without turning off auto-maintenance** (s130) | open | PR 3943 fixed the probes fixture only (REST merged); 58 others unread. | lane worker (checks)
**`waiter` refuses a short bounded pause** (s137) | open | PR 3686 refuses long waits; no short-pause allowance found. | guard split
**[Needs plan] Prior-work brief looked in the wrong transcript folder** (s141) | open | No session-id to transcript helper found. | Roles (briefs)
**[Needs plan] guard process-args refused a variable named `ps`** (s142) | open | No fix found. | guard split
**[Needs plan] Repo-wide rule tests not run before ready (PR 3977)** (s143) | open | .github/stamp.json readyChecks (checked) holds no rule-audit suite. | lane worker (checks)
**"Rules and records move together" fix text could be plainer** (s152) | open | lint/compliance_probes.py:1454 still has no leading "one line per record" fix text found; low value. | lane worker (checks)
**The model-override line cries wolf** (s155) | open | hooks/local_time.py:145 still prints the line when the model is the role default. | Roles (E8 holds the wording question)

## CLOSED (fix on main or PR merged)
**PR merged after the merge tool refused it** (s2) | closed | PRs 3803 (judge the app's auto-merge switch) and 3687 (owner-yes gate covers auto-merge) both merged (REST). Owner 14:04 CST 2026-11-23: "the fault was in the mergetool not degen pr 656"; no part-2 gate chosen. | none
**A spawner lists work as waiting when only a shared file blocks it** (s7) | closed | PR 3684 and PR 3960 merged; lint/report_guard.py `unstarted_problem` (line 1487) refuses a wait on another PR with no code need and no measured conflict. | none
**Janitor `--attended` run removes no merged worktree** (s15) | closed | janitor/sweep.py:968 passes `float("inf") if attended else idle` into `_strict_keep`, so attended no longer gets idle None; the folder-gone case is PR 3898 (`absent_is_out=True`). | none
**An interim agent notice reads as done** (s16) | closed | PR 3941 merged; hooks/stall_watch.py `scan_jobs(keep_waiting)` (line 806) keeps a notice ending in the waiting text open (decision stall-watch). | none
**Mutant and red-run scratch copies fill the disk** (s18) | closed | PR 3831 (name bin/red-run where agents make a mutant; replaced PR 3774) merged; bin/red-run copies the commit tree to a temp root and deletes it at the end; agents/reviewer.md:15 uses a red-run copy. Owner 14:04 CST 2026-11-23: "if consultant is able to add it to the merge flow then yes it can". | none
**Sessions misread the review cap as three rounds plus a net-value test** (s26) | closed | CLAUDE.md:35 on origin/main reads "A round that passes ends review ... Round 3 comes only after a round 2 FAIL"; owner 10:26 CST 2026-11-24 "its been a large pain". | none
**A local `merge N --confirm` merges with no proof of the head** (s30) | closed | PR 3863 (stamp value first-proof) and PR 3951 (live head's own green run) merged; .github main stamp uses requiredChecks "first-proof" (decision main-branch-protection). | none
**[Needs plan] Batch took a member whose own head was red (PR 3993)** (s33) | closed | PR 4003 merged "Batch build leaves out a member whose own run is red". | none
**T1 test browser keychain prompt** (s46) | closed | PR 3799 merged; bin/shoot:305 launches with `--use-mock-keychain`; decision render-browser-no-keychain. | none
**Background subagent waits forever on an MCP permission prompt** (s103) | closed | PR 3977 merged; rule agent-no-mcp-tools (hooks/guard.py:268) refuses a subagent's MCP call off the allow list. | none (spawner wake not built)
**A subagent can hand off or start a session** (s113) | closed | PR 3977 (rule agent-no-mcp-tools); settings.json permissions.allow has no mcp__ccd_session entry, so an agent's hand-off call is refused. | none
**[Needs plan] Merge tool refused its own fix (PR 3984)** (s116) | closed | PR 3984 merged (cancelled-only proof reads the live head's green run); PR 3996 merged. | none
**Two test_guard_beat cases fail under load** (s133) | closed | PR 3979 merged "Beat cases count work on a fake clock, not wall time". | none
**CI-wait notices fire in a repo with CI off** (s135) | closed | PR 3679 (no workflow opens no wait) and PR 3871/3872 (CI-off wake) merged. | none
**CI-wait notice in a repo with no runs** (s140) | closed | PR 3679 merged (same defect as the CI-off line, sheet line 455). | none
**[Needs plan] Background `--ready` pass read cut at 260 chars** (s144) | closed | PR 3905 merged "verdict keeps the merge tool's ready-pass line". | none
**No guard refuses a write by a read-only agent role** (s153) | closed | hooks/guard_readonly.py (rule readonly-shell-write, READ_ONLY includes Plan and the refuter) refuses shell writes outside the session scratchpad; scratchpad writes ruled a note (Sim Manager pick 22:15 CST Nov 24). | none

## DROPPED (duplicate, superseded, one-time, or another repo)
**Tracked files deleted in a live agent worktree** (s3) | dropped | Duplicate of sheet line K25 "worktree remove renames first" (owner ruling r3, 14:50 CST 2026-11-23: rename to a trash name, then delete with no fixed limit). janitor/sweep.py remove_worktree (line 2964) still runs bare `git worktree remove`, so the work is real but already planned. | K25 (lane worker)
**Worktree removed while its lane ran** (s4) | dropped | Duplicate of sheet line K33 "sweep busy by command path, part (a)". Owner 14:12 CST 2026-11-23: "maybe just add the tree by full path exception/check rather than the full on session check". Part A was PR 132; the evidence-commit half is PR 3909 (merged). | K33 (lane worker)
**Load brake is a start gate, not a write limit** (s8) | dropped | Duplicate of sheet line "Load audit plan" (and K27 brake host config). hooks/guard.py:5108 still has LOAD_FULL_DISK_GB = 5.0. Owner 14:30 CST 2026-11-23: "everything should have the same shared disk floor"; owner 10:33 CST 2026-11-24: "Agents wait in queue". | Load audit plan (Sim Manager)
**Janitor sweep calls a worktree dirty when files are copies of remote files** (s14) | dropped | Duplicate of sheet line K21 "dirty-copies label in the sweep". No blob compare against remote branches in janitor/sweep.py. | K21 (lane worker)
**`~/.claude/bin/cheap-lints` lints the live checkout, not an agent's worktree** (s17) | dropped | Duplicate of the line "`cheap-lints` run in an agent worktree uses this Mac's stable copy" (same defect, the gripe on sheet line 344). | that line
**record-writer agents and relayed owner words** (s19) | dropped | Duplicate of sheet line "relayed-owner-words-count" (Defined, not yet placed; owner only). Settled by owner ruling r18 (2026-11-10 16:46-16:57 CST); merges have the Relayed Merge Yes route. | relayed-owner-words-count
**Spawned sessions do not know who the page writer is** (s20) | dropped | Duplicate of sheet line N28 (page-writer-known) and R0b rest; no "Standing sessions" block in hooks/agent_brief.py. | N28 (Roles)
**A prior-work brief on a hook skips the settings.json hook entries** (s23) | dropped | Duplicate of sheet line N20 "brief templates: prior-work hook entries". | N20 (Roles)
**Triage is not told when a roadmap step's work lands** (s27) | dropped | Duplicate of sheet line N28 (merged-step notice); PRs 3699 and 3702 (stale live file) still open. | N28 (Roles)
**The waiting page has no "AI picks" section** (s28) | dropped | Duplicate of sheet line N28 ("code halves of the AI-picks section"); git grep finds no "AI picks" in skills/waiting-page. | N28 (Roles)
**[Needs plan] Question to owner without a prior-work check (21:29 Nov 25)** (s31) | dropped | Duplicate of sheet line L14 (past-ruling check reads the asking session's notes and transcript). | L14 (Roles)
**page-writer set to a session id goes stale** (s36) | dropped | Duplicate of sheet line "R0b rest" part (d) (degen layout-extras page-writer key). | R0b rest (Roles)
**load 282 with no brake refusal** (s39) | dropped | Duplicate of sheet line "Load audit plan" (and K27, Q13). Audit 20:09 in the sheet: the brake reads memory and disk only. | Load audit plan
**merge-blocked-both-ways** (s42) | dropped | Duplicate of sheet line "F29 hold: fg-bash-while-bg lets merge --ready and --confirm through" (owner question open) and the line on PR 3991. | F29 hold
**T2 restart prompt not checked against rulings** (s47) | dropped | Duplicate of sheet line "Resume-audit guard and plan check against past rulings". | that line (Roles)
**T2 tools differ by account (no ArtifactData)** (s56) | dropped | Duplicate of sheet line R-page. | R-page (Roles)
**T2 gripe sorted with no prior-work scan** (s58) | dropped | Duplicate of sheet line L14; owner 15:27 CST Nov 25 already in the line. | L14 (Roles)
**T3 typed owner override does not lift four refusals** (s60) | dropped | Duplicate of sheet line N32 (scoped override), named in the gripe. | N32 (Roles)
**T4 nothing reminds a private repo when CI returns** (s70) | dropped | Duplicate of sheet line C-ci; decision private-repos-no-ci line 34 states it in prose only. | C-ci
**T4 merge --confirm reads the draft-skipped head** (s81) | dropped | Duplicate of sheet line K31. | K31 (lane worker)
**T4 no clean way to work on the roadmap branch** (s84) | dropped | Duplicate of sheet line G10 B (hand-made-tree exemption, parked on owner Q2) and K28. | G10 B
**T4 CI queue time, more runners** (s86) | dropped | Duplicate of sheet line K49. Owner 22:09 CST 2026-11-24: "can instead go to the sim manager - outlook as something to get to". | K49 (Sim Manager)
**T5 ios-apps testing standard incomplete** (s91) | dropped | Duplicate of sheet lines B11.4 and K38; fold-state smoke is PR 3682 (merged). | K38 (lane worker)
**Stop hook judges report model names unevenly** (s96) | dropped | Duplicate of sheet line N10 (names it). | N10 (Roles)
**merge-confirm-repo blocks every merge in Degen** (s106) | dropped | Duplicate of sheet line "Local hats work only partly" (N16, N17); PR 3959 (open) is its fix. Refusal text still at hooks/guard_merge.py:2279. | N16 and N17 (Roles)
**other-checkout guard blocks work in own made worktree** (s107) | dropped | Duplicate of sheet lines G10 B and K28. Owner 14:55 CST 2026-11-23: narrow exemption, "nothing built". | G10 B and K28
**brief-destructive-git guard refuses a brief that only quotes git** (s109) | dropped | Duplicate of sheet line N12. | N12 (Roles)
**An agent spawn names a brief file that does not exist** (s114) | dropped | Duplicate of sheet line N13. | N13 (Roles)
**`lane-by-slug` reads a PR-body note label as a lane number** (s122) | dropped | Duplicate of sheet line "Lane-by-slug fix in guard_cite.py" (hooks/guard_cite.py:308 LANE_NUMBER is still `N\d{1,3}b?`). | that line (guard split)
**Compile gate holds lanes with no compile running** (s124) | dropped | Duplicate of sheet line "Compile lease lane". | Compile lease lane
**Worktree-create lock times out under load (Banchi script)** (s128) | dropped | Not a claude-settings file (Banchi's scripts/worktree-create.sh; the sheet's SORTED 2026-11-23 says so). Reroute to Banchi. | Banchi
**No standard resume for a timed-out run** (s131) | dropped | Duplicate of sheet line "hang-stop-first" items a and b (resume timed-out runs). PRs 3714, 3715, 3865 merged; owner 21:21 CST Nov 23: "R2 can get worked on now". | hang-stop-first
**Mutation time caps not sized to measured shard time** (s132) | dropped | Duplicate of sheet line "hang-stop-first" item b; PR 3772 and PR 3849 (no step caps) merged. | hang-stop-first
**A brief's done check names a whole suite that CI already runs** (s136) | dropped | Duplicate of sheet line N13 (whole-suite done check refused) and G5. | N13
**Brief templates do not name the checks a change will hit** (s139) | dropped | Duplicate of sheet line A2.10 (and N20). | A2.10 (Roles)
**export_page.py check_designs prints playwright not installed** (s145) | dropped | Not claude-settings: Home's setup (sheet SORTED 2026-11-23); shared render setup is PR 3799 and decision playwright-install-once. | Home
**Skill ios-apps Duo runtime names only iOS 27.0 and 27.1** (s146) | dropped | Duplicate of sheet line "Lane sim-runtime-newest-passing (Q19)". Owner 14:46 CST 2026-11-25: "dynamic in the same way everything else is dynamic like node, python, ci, etc". | Q19 lane
**SendMessage has no read receipt** (s147) | dropped | Not a claude-settings file (the desktop app); sheet says so. | desktop app
**Banchi demo-mirror job ran six hours at full CPU** (s148) | dropped | One-time event in Banchi's job; owner cost rule bars a timer; no act left here. | Banchi
**Heavy lock dropped while a bulk job runs** (s149) | dropped | Not claude-settings (home and degen tools); the sheet's own SORTED line says so. | Home and Degen
**Deploy check-in reply not enforced** (s150) | dropped | Not claude-settings (Home's tools/green-health.mjs). | Home
**Banchi pre-commit hook false `cd` error** (s151) | dropped | Banchi's own hook; Banchi filed step precommit-skips-records-branch. | Banchi
**Degen deploy bulk gate may never open while downloads run** (s154) | dropped | Not claude-settings; Degen owns the fix (the gripe says so). | Degen
