Group 15 (Records hygiene) is planned in full. Three of the queue's premises fail on main, and the stale "doing" problem covers 261 steps, not 2. Main is 6ada05f809; the roadmap branch is eb57c56f5b. Nothing was edited.

**Premises** (in `premise-format` form)
- P1 [notes] #3470 is first and the glossary lint fails from the installed copy. Source: queue. Checked 2026-11-24: **partly fails.** It holds for a cloud file copy (`lint/check_glossary.py:60` sets ROOT to the folder above the script). On this Mac the installed file is a symlink, so the run passed (exit 0), but it read the pinned live clone's git diff (:575), not the working folder's. The PR also conflicts with main.
- P2 [notes] Nothing on main flags a "doing" step whose PR closed. Source: facts file. Checked: **fails.** `laneless` in `skills/roadmap/build.py:1734` (commit 1d9e27b617, Nov 6) lists them. It reads unknown because `roadmap/live/live-work.json` was last written 2026-11-17 10:31 CST, past the 60-minute limit (:185, :887). That file still lists #3201 and #1619 as open.
- P3 [notes] #3579 needs a test-author first. Checked: **holds.** The two PR templates still differ at line 18. `check_layout.py` has no check that keeps them equal. `test_checks_step_scope.py:145,:462` list the step.
- P4 [notes] #3471 rebased to all-repos-switch-together only. Checked: **holds.** That record's :11 still says "target, not live". The other two records are already fixed on main. The PR's CLAUDE.md hunk edits rule text that main has since replaced.
- P5 [notes] #3617 needs a slug-clash check. Checked: **holds, with more.** 2 of its 28 slugs already exist on main with the same meaning (`red-job-not-in-glossary`, `sim-test-check-no-retry`). The other 26 lack the `Seen:` field that `check_record_slugs.py:23-27` requires on an added note.
- P6 [notes] #3659 is test-only. Checked: **fails.** Its REST file list adds `note_form_hit` to `hooks/guard.py` (+61 lines), a log-only write-time line. Its brief half is already on main (`check_record_slugs.py:176-181`).
- P7 [notes] Two steps are stale at "doing". Checked: **holds, but there are 261.** That many doing or active steps name a PR closed in the Nov 19 sweep (step files compared with `plans/stale-drafts-2026-11-19.md`).
- P8 [read] Decision `notes-sightings-expiry` exists. Checked: **fails.** No such file is on main, yet `docs/notes/README.md`, `docs/debts/README.md:22` and `check_record_slugs.py:23` cite it. The ruling sits only in roadmap item `waiting/items/notes-sightings-expiry.json` (owner, 2026-11-07 14:41 CST, picks a and b).

**1. Items** (red tests per test-practices P2 and P11)
- **A. Glossary check from the installed copy (#3470).** Defect, low value: every caller on main runs it in place (`checks.yml:627`, `agents/record-writer.md:25`). Fix: when the script's own folder has no GLOSSARY.md, find the claude-settings checkout the way `bin/merge:18-25` `find()` does. Drop the PR's "current folder first" rule: it makes `compliance_probes.py:1336-1341` read a child repo's glossary. Its notes.md line becomes a note file, with a slug of 32 characters or fewer (the PR's is 41). Red tests: a plain copy with no glossary reads the checkout; the PR's own symlink case, whose first rule returns the live clone (`find_root`, step 1). Files: `lint/check_glossary.py`, `lint/test_check_glossary.py`.
- **B. step-state-reads-live.** Defect. Fix: extend `laneless` (:1734). When the live file is stale, a doing step whose `pr` is missing from `open_pulls_rest` (:1497) and has not landed prints the existing "stalled step … (set to todo)" line. Add no new status (the GLOSSARY "step status" row, :241). It makes no extra GitHub read, because the open-PR list is already read once per build. Red test: in `skills/roadmap/test_build.py`, a stale live file plus a doing step with a closed `pr` expects that line; today it prints "unknown". Separately, triage sets the 261 steps to `todo` as a records write, not a lane.
- **C. Two PR template copies (#3579).** Defect. A test-author moves the step name at :145 and :462 to the must-stay-unscoped list, then the PR merges on green (merge-practices M3). Ambiguity: the PR body says line 18 leaves the `.github` copy, but its file list adds a line to the template copy. The lane states which way it goes. Simpler route the refuter should weigh: delete the second copy and point `skills/project-ops/SKILL.md:62` at `.github/pull_request_template.md`. That overlaps group 21 item 4. Fold the duplicate step `pr-3579-pr-template-copies-equal` into `pr-template-copies-equal`, and re-point that step's `pr` field from #2708 to #3579.
- **D. all-repos-switch-together (#3471).** Stale record. Start a fresh docs-only lane on that one file, after Q2. It files an owner ruling, so a fresh reviewer reads it. The record's :11 cites "act 4 of R42"; my grep of `docs/plans/restart-plan.md` found no such text (unknown).
- **E. 28 triage notes (#3617).** Stale record. Rebuild: drop the 2 clashing notes (re-adding one would count as a second sighting and turn it into a debt). Give the other 26 `Seen: <date> x1` (no more than 30 days back). One read-only sweep confirms each is still true. `check_record_slugs.py` holds the form (M7).
- **F. Write-time log for the old notes file (#3659).** Drop. The log has no named reader (rule outcomes-mechanize-rules). The rule already reaches every agent at start, and hand-in refuses a new line (`check_record_slugs.py:15,:225`).
- **G. widening-rule-guideline.** Part (a) is done: `uniform-over-variants.md:7`, `question-form.md:25`. Part (b), the wording, still says "never" (`hooks/question_form.py:356-368`). It is an owner question (Q1). If yes: rebuild the wording hunks from #3201, which passed 3 rounds plus lane lint before the Nov 19 sweep closed it. The chat check matches this text, and 17 files hold it, so test-author first, then review.
- **H. notes-sightings-expiry.** (1) RECORDED: write the decision file from the roadmap item and #1619's draft, adapted to `docs/notes/`. (2) BUILT: the janitor deletes a note whose `Seen` date is past `SEEN_EXPIRY_DAYS` (`check_record_slugs.py:248`), reusing `parse_seen` (:261). A note with no Seen field stays. Red tests: 31 days old is deleted, 30 is kept, no field is kept. (3) `--next-debt` (`check_record_slugs.py:32`) has no caller in skills or decisions. Wire it into the batch brief for the owner's "one debt-fix lane per batch".

**2. Lanes**
- In parallel now, on separate files: B (`skills/roadmap`); C; E (record-writer); H(1) (record-writer); A.
- After the owner answers: D (Q2), G (Q1).
- After H(1): H(2) and H(3).
- Triage writes (the 261 statuses, the step fold) wait on the triage lease, role plan lanes 3-4.

**3. Owner questions**
- Q1. Is the Nov 6 "more guideline-like" wording still wanted? a) yes, rebuild from #3201 (recommended: never superseded on any record I found); b) no, mark the step done.
- Q2. The State line of all-repos-switch-together: a) name the 7 granted repos and say the rest wait (recommended: the smallest true statement); b) live for every repo, from "No now everyone merges" (owner, Nov 16); c) retire the record.
- Q3. #3617 left 2 bullets of owner words with no home (outbox lines 849 and 1344). Show them to you before they are lost.

**4. Drop or close**
- Close #3659 as `wontfix`, and #3470 and #3471 as `replaced`. Hold the closes until group 17's labels land, as the owner did for #3489 and #3304 at 17:48 CST.
- Fold the duplicate #3579 step. Set `widening-rule-guideline` and `notes-sightings-expiry` to `todo`.

**5. Risks**
- The claude-settings page stays paused (owner 17:17 CST), so B's output has no regular reader until role plan lane 5.
- There is a second build.py: the roadmap branch's own `roadmap/build.py` (384 lines, no `laneless`), which its README.md:15 commit recipe runs. Record it as a note.
- H(2) could delete many notes at once. Run the janitor's preview before `--confirm`; git keeps every deleted note.
- G's text is matched by the chat check. A reader left out of the change breaks the widening mark.

Unknown: whether #3470's tests pass today (not run), and whether the cloud copy still fails (last read by triage on Nov 15).