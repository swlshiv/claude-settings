Counts: closed 3, dropped 10, open 14, unsure 10 (37 items: 16 from "Defined, not yet placed", 21 from the "live"/"maybe live" loose-file lines). Evidence read 21:30-21:55 Nov 28 against origin/main and REST. Form: item | bucket | evidence | lane, or the fact that would settle it.

## unsure
verdict-prints-pass-on-fail | unsure | bin/verdict:8 and :42 already read a unittest `Ran N` line plus a following `FAILED` line as FAIL; the reported run (PR 3988 lane, 21:30) is unverified and no log is named | the failing run's log: if its FAILED line did not follow a `Ran` line at line start, it is open (guard split? no: lane worker, bin/verdict)
Step writes that need the triage lease | unsure | PR 3470 on REST is "The glossary check finds GLOSSARY.md from an installed copy" (open), not a step write; step one-owner-per-pr on origin/roadmap is status blocked; B15.8 and B16.5 not found | which step file each of B15.8, B16.5, B20.1 and "PR 3470 step" names on origin/roadmap
fb-1529-1 parked items return to the gripes pool | unsure | lane-order-plan-1739.md:72 "ask not read"; no inbox file found under ~/.claude | read the old-inbox ask text
fb-1859-1 Haiku check, rulings moved to a less-protected branch | unsure | grep of done-work, owner-decisions and open-work finds no run of it; lane-order-plan-1739.md:72 calls it Sim Manager's work | whether Sim Manager already ran the check (a read-only Haiku read)
fb-0116-1 Sonnet audit of the Opus-grant "review" wording gripe | unsure | no trace in done-work or owner-decisions; lane-order-plan-1739.md:72 Sim Manager's work | whether the audit ran
fb-1608-6 cross-check the role plan against what landed | unsure | owner-decisions:510 "Asks whether Sim Manager and Roles have level-set one order for the role plan against what landed" (no answer shown) | whether Sim Manager and Roles level-set an order
R4/Q5 daily-run skip, second half | unsure | docs/decisions/ci-cut-in-steps.md:36 says "Known gap: none for the daily skip"; push-skip-on-proven-tree.md:29-31 holds a consultant pick that departs from the owner's 19:02 CST Nov 23 option b; "QF a" 10:12 CST Nov 24 not found in owner-decisions | whether main's push run skips suites when a green daily proved the tree (read actions/push-skip/push-skip.py)
15.Q1 all-repos-switch-together | unsure | README.md:384 holds the question; open-work:245 B15.7 D waits on it; decision all-repos-switch-together is on main; owner 12:58 CST Nov 16 "everyone merges" (standing-merge-grant.md:7) may already answer (b) | owner word: does "everyone merges" answer 15.Q1 (b)?
Owner words F35, F49, F48, F54 and the 19:11 reaper order | unsure | F48 patch grant = owner-decisions:599 (C1 "Ah yes absolutely approved"); F54 batch hat = :606; reaper 19:11 = open-work P8; F35 "guards being split" = guard split queue is live; F49 "page writer should be N/A atm" not found by grep | find F49's words in the log; the other four are homed (would be dropped)
Designs inside large page HTML (mockup-home:5): confirm Home follows it | unsure | docs/decisions/mockup-home.md is on main but covers git as each artifact's home; the line is about the Home repo, not read | read Home repo's mockup practice (another repo; needs owner word to work there)

## open
guard-kill-family-red-on-main | open | reproduced 21:5x Nov 28: `GUARD_FAMILY=kill python3 hooks/test_guard.py` on an export of origin/main (no .git) shows 4 FAIL lines, all reason lacks 'did not start' (PPID-1 pid; pid with live parent; two macOS-only cases naming debt kill-tag-platform-binary-blind); CI shards (checks.yml:1654-1821) set no GUARD_FAMILY, and the two macOS cases are likely Linux-skipped | guard split lane (read whether CI runs the 4 cases; PR 3988, open, touches the same kill section)
relayed-owner-words-count | open | open-work line itself: owner 10:49 CST Nov 25 "yup B"; 21:30 Nov 28 "something I approve of and can land"; changes approval checks a session may not edit; owner-decisions:132 shows ruling r18 settled relayed grants and admits one checked form | needs owner word (his own edit); Roles offers a read-only file list
concept pages (pick 14a) | open | PR 4038 REST open, not merged ("Concept page pilot: merging"); owner 21:29 Nov 28 "approved" | Roles
round-3 outcomes tracked where the owner sees them | open | PR 3967 REST merged (R3 FAIL, net value zero); owner-decisions:491 C4 approved, still open "what if a repo has no page?"; owner 20:03 Nov 28 "thats good" | Roles (one plan with Q26 b)
MISSION split-method | open | claude-settings-group-plans/split-method-mission-plan.md written 20:16 Nov 28; owner 20:03 Nov 28 pick 6a; refuter and build not shown | Roles plans; ci-hygiene edits go to the consultant queue (done-work:174); no lane of the four owns skill edits
K49 CI runners (runner count, queue time) | open | org move done 03:20 Nov 27; ci-queue-remeasure.md: Nov 25 median wait 6.8m, p90 27.7m; owner 00:34 Nov 26 he does the org move and job-cap ask himself | needs owner word (his job-cap ask) before any plan
Spend log, on-demand report (14.Q1) | open | owner 14:27 Nov 26 "leave this as an open question for now" (14.Q2); PRs 2662 and 2663 closed unmerged, no spend-log decision on main (git ls-tree) | needs owner word (14.Q2, with page item 540)
Refresh of personal skills, mods and themes | open | owner 11:12 CST Nov 24; confirmed owed 14:27 Nov 26; no plan file in group-plans | no lane: waits on the later mod work plan (Roles when it starts)
red-run reads Playwright indented FAIL lines as crash | open | bin/red-run:126,132 call only CLASSIFIERS["fail_line"]; FAIL_LINE is `^FAIL(?::|\s|$)` at line start (hooks/mutate_shared.py:646); classify_playwright exists (:1105) but red-run does not choose it; cited lines 119,125 have moved | lane worker (check by one Playwright-shaped fixture first)
SKILLS REVAMP NOTE for ci-hygiene | open | text is in claude-settings-consultant-owner-questions.md:48; split-method-mission-plan.md has none of its five points (grep) | feed into MISSION split-method plan (Roles/consultant); owner 17:20 Nov 24 "comes later"
I3 child debts with no Retire line | open | group-plans/README.md:194 (fold into I1 wiring, waits Q2); not on open-work (B12.1 and B12.2 are K32 and K37) | lane worker
F44 readonly-shell-write refused git merge-tree --write-tree | open | guard.py:6176-6183 holds rule readonly-shell-write; open-work:429 and :446 are sibling false alarms; this form not on the sheet; not reproduced | lane worker with :429/:446 (reproduce the refusal first; gripe owed)
PR 3380 runner merge [--priority-rows] | open | REST: open draft since Nov 14; main has only docs/notes/priority-row-form.md, no flag in merge/; not on the sheet | lane worker: revive or close
B14.5 close; archive branches for PRs 2662, 2663 | open | both PRs closed unmerged (REST); origin still holds heads spend-log-batch-decision and usage-brake-decision with no archive/ copy; usage-brake ruling is on main (0fceff7d7b) | lane worker: archive push then delete (standing branch-delete grant)

## dropped
Load audit plan | dropped | superseded: load-fix-plan.md (Nov 25 19:53) and swap-pressure-plan.md (21:42) are the plans; items went to pick 9 machine lane (open-work Questions line "Pick 9", started 20:08 Nov 28) | none
fb-1606-1 Sim Manager plans ci-hygiene overhaul | dropped | duplicate of sheet line "MISSION split-method" (names fb-1606-1 as its source); plan exists | none
Q7 Git for Windows upgrade | dropped | duplicate of open-work:187 (lane windows-git-pin-check prints the winget command); the owner act is the command it prints | none
Yours to bring back: agent-model-cap as a whole concept | dropped | duplicate of the sheet line "Owner interviews owed" (names it) | none
A1.4 rest, lane-effort-pin re-point | dropped | duplicate of open-work:132 (N35); debt lane-model-recheck on main says owner ruling pending | none
B12.1 notes-check-every-repo, B12.2 debts-readme-todo-home | dropped | duplicates of open-work:241 (K32) and :222 (K37) | none
F63 agent rm -rf of folders it did not make | dropped | duplicate of open-work:326 ([Needs plan] 22:40 CST Nov 25) | none
20:16 Spotlight setup for a new Mac | dropped | duplicate of open-work:256 (L13); owner-decisions:615 "installer prints a setup checklist"; plan machine-setup-exclusions-plan.md | machine lane (L13 already there)
Stale draft list 3709, 3286, 3328, 3659, 3270 | dropped | duplicate of open-work:301 ("Stale idle drafts nobody revives"); all five REST open | none
Residue drafts 3709, 3702, 3699 | dropped | duplicate of open-work:301 (3709) and :450 (3702, 3699); all REST open | none

## closed
A3.10 = 20.Q1 local session key | closed | owner chose (a) 10:38 CST Nov 24 (done-work:172); PR 4029 REST merged 2026-11-29T02:34Z "Roster and own-session reads accept a local session id". The related cloud-only slip is open-work:353 | none
F43 verdict drops the no-checks line | closed | commit 876fb84bff on origin/main "verdict keeps the no-checks ready-run lines" (in batch PR 3993, merged); bin/verdict:25. The dry-merge line half is filed as note docs/notes/verdict-drops-dry-merge-line.md | none
Home Assistant old page paths (PR 3683) | closed | PR 3683 REST merged 2026-11-21; HASSIO_REASON text on main (docs/decisions/guard-remedy-not-to-owner.md:254) | none

## Questions for the owner (carried, not bucketed; [answered] and [ruled] are tags from the sheet)
- allow-entry-lane-own-merge-hold: settings.json `autoMode.allow` entry "Lane Own Merge" still says the private repos (q_max, degen, home, ios-adblock
- [answered] Pick 9 fourth lane for machine work (janitor, load, shared venv, leases: L5 to L9, worktree reaping, K20 to K35, B3.4b, PR 3988, K27, K30
- [answered] Pick 10 merge queue after the probes: 10a Opus plan 3 on the probe facts, cloud probe first (recommended); 10b leave off
- [answered] Pick 7 shared-savings home: 7a record only, reached through agent start text (recommended); 7b record plus a CLAUDE.md rule
- [answered] Pick 8 shorten agent files: 8a keep and add pointers; 8b shorten after the per-agent-kind load is measured (recommended); 8c shorten now
- [answered] Pick 6 split-method mission: 6a one mission with the check-hygiene overhaul (his 17:39 words lean here); 6b keep separate
- Cloud ps for PR 3988: run `command -v ps || echo MISSING` in a cloud session of claude-settings and say the output
- Handoffs into a new private repo (backup)?
- PR 3991 (merged) lets merge --ready and --confirm past the foreground rule: keep, narrow or revert?
- Q4 resource-manager hat (A3.5, N26): what it may message, and never does; owner 18:17 said it may say "pause work": a coordinator for the device, no
- Q5 roles-resume-by-name: change the rule so an agent past the 30-minute worktree removal gets a fresh agent with the old report (Roles pick: change;
- Split CI job checks-hooks into smaller checks, as the guard was split (owner 16:24 Nov 26 in Roles chat: 'could there be an argument to potentially 
- Page item 540, usage-brake account scope: does the brake apply only to accounts with a percentage usage limit, and does it clash with his Nov 1 17:5
- Culture as concepts, not patterns: brainstorm how a concept (example: cite by id or title, never by position) becomes something Claude applies every
- [answered] Opus go for held plans: ANSWERED, owner 17:22 Nov 28: builders run Sonnet ("sonnet will be fine as long as the planned briefs ... are hig
- Owner interviews owed (held by owner 00:47 Nov 25: unfleshed items wait for an interview): gripes marked 'Needs owner interview: yes': **Stale text 
- Fold "meanwhile" into the Waiting-on line
- Lane 2 PR 3 suite list
- [split] A triage session's own-PR proof for a local merge
- [split] Q13 load values (B6.4): measure on this Mac after the brake host config is on main, then bring the numbers for his yes
- Q17 (5.Q1) relay Banchi's two map items and the readyChecks note to the other repos' triage: (a) relay (b) claim step runs map-fix (c) leave
- Q22 notes with no Seen field (15.Q3): (a) expire by git date
- Q27.4 main-ref git hook: (a) print a check line (b) install it (c) core.hooksPath; recommend (a)
- Q27.5 which other 10 repos adopt claude-settings
- Q32 lane-touched-tests on draft PRs: keep on drafts, or run at ready only? 483 of 2,983 runner minutes, 16:41-18:56 UTC Nov 25 (180 runs)
- Q34 is a guard a watcher that needs a cost test (owner 2026-10-21: "Watching must cost less than what it watches")?
- R1 plan parts 1-2 for the shared-savings mandate (R29) (= P1: shared-savings look-back and refuter read): not yet granted; take (P1): plan it after 
- 11.Q1 (go with N5); text in claude-settings-group-plans/README.md
- F29 hold: fg-bash-while-bg lets merge --ready and --confirm through (guard.py; three records say foreground only)
- F29 hold: stopped-step reading
- F29 hold: iPhone slice 2, delete or print
- P5 L3 idle sessions (= C-cold idle sessions go cold): take: close the three over 2 days old (claude-settings, home, Degen waiting-export-handback); 
- P6 swap/pressure: owner picked (a) 21:46: K30 first, then measure pressure (Sim Manager reads it once per turn's checks, no timer); pressure-brake l
- P8 reaper approval (19:11) premised on 28-34 GB; measured 2.54 GB in 56 trees
- Session-start card is back (owner 16:05 and 16:14 Nov 28). Decision start-session-not-pretooluse: the desktop app shows "Allow Claude to start the s
- [ruled] Session title rule for every role: RULED, owner 17:22 Nov 28: `<Role> <Repo>: <topic with a character limit> - <account if possible>`. Build: one fo
- Feedback inbox has no named reader for pruning and none is mechanized (owner asked 16:32 Nov 28; his earlier "reader" ask not found in the tracking 
- Lane handoff questions not on the sheet (Opus audit 16:47): four owner picks to reverse (model-word-picks, fable-first-word, agent-no-mcp-picks, con
- Route B lanes A and B (unstarted)
