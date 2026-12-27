# Used-up one-time grants, audit of main 754fa6ee51, 2026-12-27

An agent made this list. The session checked only a sample.

Done: audit at origin/main 754fa6ee51. I found 70 rows: 20 DELETE, 36 REWORD, 14 KEEP (4 in force, 10 unknown). Nothing was edited.

**The two unsettled ones**
- **Opus for child clean-up sessions: KEEP, the job is not finished.** The CI speed lane's handoff says "banchi and q_max done, four repos left" (handoff/ci-speed/HANDOFF.md:32 on origin/archive/ci-speed-handoff-dec27, dated today, not on main). Line 114 says ios-adblock, home, degen and mailaudit still wait.
- **"yes ull be granted for any pr here" (docs/decisions/owner-override.md:148, 12-24 17:14): DELETE is safe for the change it was given on.** Session session_01MVD32MgSqMjfNMABMHAcEa opened PR 5774 (closed unmerged, replaced), PR 5799 (merged 12-25) and PR 5842 (merged 12-25), all for the frozen-path override. Whether that session has ended is unknown.
  - This row is in addition to the 70 below (so 21 DELETE, 71 rows in all).

**List** (paths under docs/decisions/ unless shown; "PR n" = that pull request, state read by REST)

.claude and agent-model-cap
- .claude/CLAUDE.md:47 | "Opus 5.6 Medium with Ultracode", 12-25 | child clean-up sessions | four repos left | KEEP
- agent-model-cap.md:68 | same quote | same | same | KEEP

auto-mode-owner-acts.md (each yes was one edit; the edit is made; the live allow entry rests on the quote)
- :93 | "pick a", 11-14 | print the review record | settings.json:114 | REWORD
- :97 | "Amend ... 'Merge Tool Read Checks' now", 11-15 | widen one entry | PR 3533 merged; settings.json:113 | REWORD
- :112 | "add the relayed-yes grant ...", 11-07 | add grant and entry | entry since removed (:110); the live ruling is in .claude/CLAUDE.md:25 | REWORD
- :116 | "yes, add the Lane Own Merge allow entry", 11-16 | add entry | settings.json:115 | REWORD
- :139 | "go: add the 'Own Branch Lease Push' entry", 11-07 | add entry | PR 2350 merged | REWORD
- :183 | "add ...add_repo and ...archive_session", 11-01 | add two tools | PR 976 merged; settings.json:78-79 | REWORD
- :184 | "yes add this to permissions", 12-24 | add delete_trigger | PR 5768 merged; settings.json:80 | REWORD
- :192 | "(which you may add/have)", 12-25 | add Cloudflare tool | settings.json:68 | REWORD
- :203 | "yeah allow it", 11-06 | allow send_message | PR 1372 merged; settings.json:81 | REWORD
- :213 | "yup granted", 12-02 | build shared read-only allows | PR 4184 merged | REWORD
- :251 | "you add a permission rule for that command", 11-17 | Main Installer entry | settings.json:110 | REWORD
- :261 | "add an allow rule for exactly the reinstall command", 11-13 | Session Installer entry | PR 3323 merged; settings.json:109 | REWORD
- :271 | "put this command in our auto allow list", 12-24 | Session Inbox Write entry | settings.json:118 | REWORD

Other decisions
- child-list.md:10 | "on yes PR 3947 merges as it is", 11-25 | one merge, plus private repo names may appear | PR 3947 merged | REWORD (keep the names rule)
- ci-job-caps.md:15 | ruling "c", 12-06 | merge PR 4115, then remove the lint time bound | PR 4115 merged; bound removed | REWORD (no time bound on lane lint)
- ci-pins-newest-interpreter.md:13 | "this", 11-25 | install pinned git on Mac and Windows | unknown | KEEP
- copied-lists-fail.md:13 | "approved", 12-25 | q_max drops its own hook copy | "built in q_max" (HANDOFF.md:14, q_max itself unchecked) | REWORD (q_max start script takes the hook from here)
- copied-lists-fail.md:91-95 | "oh fix these after verifying...", 12-17 | three typed copies | PRs 5003, 5016, 5063 merged | DELETE
- copied-lists-fail.md:96 | "yes I agree", 12-19 | fetch the record branch at start | built per the record | REWORD
- draft-until-reviewed.md:17 | "you'd be taking ownership of these", 12-23 | cloud parity lane marks handed jobs ready | PRs 5588, 5602 merged; session end unknown | REWORD (lane marks its own PR)
- gone-workspace-derived-data.md:28 | "Approved", 11-29 | PR 4052 removes 76 folders, that PR only | PR 4052 merged | REWORD
- gripe-loop.md:40 | "a one time cleanup for now is for sure approved", 12-02 | clean up a stale file | unknown | KEEP
- guard-reads-turn-guard-on.md:5 | "a blind opus agent ... land all the fixes", 11-24 | one Opus review and its fixes | per-file rule is built | REWORD (that rule)
- guard-reads-wrapped-commands.md:5 | "yes merge guard fixes", 10-17 | one merge | PR 494 merged | REWORD (guards judge the wrapped command)
- guard-split-by-family.md:14 | "Approved", 11-25 | merge four overlapping rule pairs | unknown; verdict-pipe and ask-alone are still separate ids | KEEP
- guard-split-by-family.md:19 | "approved", 12-23 | one line in agents/refuter.md | line at refuter.md:32 | REWORD (the refuter checks where shared code goes)
- inline-code-guard.md:5 | "approved", 12-03 | build, then allow -c/-e; merge on typed yes | PR 4211 merged; settings.json:14-15 | REWORD (guard reads that code)
- inline-code-guard.md:7,9 | "approved" (M3, M5), 12-03 | two build steps | PR 4211 merged | DELETE
- install-sh-stays-off-windows.md:12 | "this" (Delete now), 12-18 | delete dead code | step 5 built, PR 5055 | DELETE
- lanes-run-no-full-ci-job.md:32 | "yes u may but u cannot enqueue it until i approve", 12-18 | the PR that added the fallback login | PR 5041 merged | REWORD (fallback login counts)
- lease.md:9 | 12-11 16:18 one-time stopgap (no quote) | page writer key | replaced by the lease | REWORD
- local-time-central.md:67 | session pick on his 11-14 words, not typed by him | PR 3484 only | PR 3484 and port 4974 closed unmerged | REWORD (header stamp form)
- outsider-fixed-numbers.md:25 | "45a is approved", 12-02 | build the record's home | hooks/limits.json exists | DELETE
- outsider-fixed-numbers.md:30 | "approved...", 12-02 | one paid hook test | run, docs/plans/hook-cap-test-1202.md:5 | DELETE
- outsider-fixed-numbers.md:31 | "go" (plan 54d), 12-02 | build, test, flip a row | unknown (line 120 still cites it) | KEEP
- outsider-fixed-numbers.md:32 | "55 a is approved", 12-02 | one more paid test | run, hook-cap-test-1202.md:30-37 | DELETE
- outsider-fixed-numbers.md:43 | "yeah let it merge, but...", 12-13 | one merge of tagged limits | PR 4748 merged; rows since removed (:13) | REWORD (a tagged limit stays flagged)
- page-moves-off-claude-artifacts.md:29 | deploy grant, 12-25 (no quote) | the test page deploy | deployed 12-25 | REWORD (a redeploy needs his word)
- page-moves-off-claude-artifacts.md:45 | pick a, item 1325, 12-24 | Designs tab before the switch | unknown | KEEP
- page-moves-off-claude-artifacts.md:188 | own-1097-a, 12-11 | build slice 2, no deploy | unknown whether complete | KEEP
- page-moves-off-claude-artifacts.md:304-305 | "spawn a cloud session to start card 1293" 12-23; card 1333 12-24 | build chat read and send | both deployed in the live test; PR 5579 merged | REWORD (no chat or send key without his word)
- pr-ledger.md:97 | 11-30 backfill, once | label old PRs | done 12-02 | DELETE
- pr-review-record.md:122 | same as lanes-run:32 | same | PR 5041 merged | REWORD
- precompact-handoff.md:105 | "approved", 12-06 | two glossary rows | GLOSSARY.md:37-38 | DELETE
- questions-go-to-owner.md:31 | 12-11 one-time stopgap | page key | "until then" in the line | REWORD
- records-index-at-merge.md:15 | "approved...", 12-24 | drop page-commit words | no "page commit" left in either CLAUDE.md; the standing "Drop dead words" grant has its own quote | DELETE
- session-messages.md:66 | "granted 13:38", 12-26 | mail watcher fix | PR 5911 merged | REWORD (mod watches local mail)
- session-title-status.md:23 | "go", 12-22 | build the codes | record says Built | DELETE
- session-title-status.md:41 | "granted", 12-25 | build new title shape | built | REWORD (six kinds; when words change)
- session-title-status.md:43 | "gotcha approved", 12-25 | list repos in the short-name table | SHORT_NAMES, :78 | DELETE
- shared-savings-mandate.md:9-11 | "approved" / "yes", 11-25 and 11-28 | record the mandate and pointer | record and CLAUDE.md pointer exist | DELETE
- shared-savings-mandate.md:13,25 | 12-05 parts 1-2 of R29 granted | build the cross-repo job finder | step shared-job-finder is todo | KEEP
- shell-scripts-check-out-lf.md:5 | "approved", 12-07 | one merge, one re-checkout | PR 4500 merged | REWORD (LF everywhere)
- stable-branch.md:39-41 | "it's up to you so feel free", 11-25 | latitude on route B | unknown whether route B is built | KEEP
- stall-watch.md:282 | "approved for now", 11-29 | one temporary skip | replaced by the marker prefix | REWORD
- time-limits-end-hangs-only.md:46 | "approved", 12-06 | merge PR 4115 then remove bound | PR 4115 merged | REWORD (ruling home)

docs/design, docs/notes, docs/plans
- design/intercom-pane-controls-notes.md:5 | "approved", 12-22 | pane send controls | unknown | KEEP
- design/strip-reply-notes.md:76,91 | "great approved", 12-24 | keep unsent words | PR 5744 merged | DELETE
- notes/auto-merge-matcher-draft-3008.md:1 | page item 459 a, 11-09 | add two tools to the matcher | both at settings.json:312 | DELETE
- notes/gh-quota-budget-round4.md:1 | 780 c grant | a fourth review round | round failed; PR 3288 closed | DELETE
- notes/git-home-plan-12-16.md:1 | page item 734 | move readers to git | unknown | KEEP
- notes/grant-scope-lane-start.md:1 | typed yes (item 638), 11-12 | start one lane | lane started per the note | DELETE
- plans/coordinator-duty-sheet.md:5 | "approved", 12-10, marked unbacked | a second PR | unknown | KEEP
- plans/coordinator-duty-sheet.md:85 | "approved", 12-16 | one guard change | dropped; PR 5094 closed | DELETE
- plans/hook-cap-test-1202.md:5,30 | 12-02 grants | paid test runs | results recorded | DELETE
- plans/messaging-prs.md:58,59,313 | "yes tag/close", 12-23; 12-21; 12-23 | close PRs 3270 and 3578, merge 5579 | all done | DELETE
- plans/restart-plan.md:26,29,55 | "yes land #2591 before archive"; "i see yes fix it then", 11-11 | one-off merge and freeze exceptions | PR 2591 merged; settings.json:312 matcher covers GitHub tools | DELETE
- plans/switch-this-repo-page.md:13 | deploy grant covers test page only, 12-25 | limit on the switch | live | KEEP

**Quote is the only source of a rule still in force** (rewording must keep the cite)
- settings.json:115, and auto-mode-owner-acts.md:93, 97, 116, 139, 183, 184, 192, 203, 213, 251, 261, 271 (the allow entries)
- child-list.md:10 (private names allowed)
- draft-until-reviewed.md:17 (cloud parity lane marks handed jobs)
- lanes-run-no-full-ci-job.md:32 and pr-review-record.md:122 (fallback login)
- outsider-fixed-numbers.md:43 (flag rule)
- page-moves-off-claude-artifacts.md:29, 304, 305 (deploy and keys need his word)
- hooks/limits.json:133, 144, 223, 322, 345, 402, 413-446 (live limits)
- push-skip-on-proven-tree.md:49 and test-strategy-reset.md:27 (daily schedule: the source is the consultant's reading, not his typed words)
- Build yeses that record why a built guard or tool exists (not in the 70; keep): cant-claim-needs-probe.md:5, search-claim-matches-search.md:5, question-form.md:37, lanes-run-no-full-ci-job.md:36, session-tiers.md:158, check-before-add.md:13-15

**Coverage limits**
- The search matched lines that hold both an owner cite and a grant or act word. A cite split over two lines can be missed.
- The roadmap branch and other repos were not audited.
- docs/debts gave no row.
- Outside the ask: standing-merge-grant.md:19-20 still grants acts to the retired batch runner.


## The session's sample

- Ten pull requests were read by REST: all as the list says.
- copied-lists-fail.md:91-95 also records what landed, so cut it by hand, not whole.

## The unknown rows, checked again 2026-12-27 (main e1ad55b80c)

A second agent made these verdicts. Totals now: 23 DELETE, 43 REWORD, 5 KEEP.

- ci-pins-newest-interpreter.md:13: DELETE. tool-pins.md:11 holds the same ruling.
- gripe-loop.md:40: REWORD. The open sheet became roadmap steps (fb809fe8db).
- guard-split-by-family.md:14: KEEP. Two pairs are left: verdict-pipe into check-tail, ask-alone into agent-model-cap.
- outsider-fixed-numbers.md:31: REWORD to the hook-text-chars row of hooks/limits.json.
- page-moves-off-claude-artifacts.md:45: REWORD to decision mockup-home. PR 5665 merged.
- page-moves-off-claude-artifacts.md:188: REWORD, drop the grant. PRs 4652, 4667, 4668 and 5728 merged.
- shared-savings-mandate.md:13,25: KEEP. Step shared-job-finder is todo.
- stable-branch.md:39-41: REWORD, keep his purpose quote. PR 3964 merged.
- design/intercom-pane-controls-notes.md:5: REWORD to decision intercom. PR 5420 merged.
- notes/git-home-plan-12-16.md:1: DELETE. PRs 5728 and 5897. The Relayed Grant entry in settings.json still names the old page read; its reword needs the owner's typed words.
- plans/coordinator-duty-sheet.md:5: REWORD, drop "unbacked, to be filed". PRs 4674 and 4952 merged.
