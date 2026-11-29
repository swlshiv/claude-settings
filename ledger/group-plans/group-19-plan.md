Group 19 (guard precision and small keepers) gets 7 lanes, 4 closes and 2 owner questions. Three queue premises are wrong. #3656 and #3660 already have their product code built on their branches. #3244 adds refusals; it does not cut false alarms. #3380 allow-lists a flag that main does not have. Every PR head is 1.5k to 6k commits behind main 6ada05f809. Nothing was edited. All reads ran except where marked unknown.

**Premises** (source kinds: Q is the queue at line 109, F is the facts file at lines 821-850; all checked against code and REST):
- Q/F "#2851 is ready, review done, merge-clean": partly fails. It is open, not draft, mergeable_state unknown, 1531 commits behind; main has 132 commits on guard.py and 156 on merge.py since its base.
- Q "#3244 with #3339 cuts false alarms": fails for #3244. Its body says it "only adds refusals" and carries 3 false-alarm debts. Holds for #3339.
- F:827 "#3656 is test-only; the check and listing mode still need building": fails. Commits 4c30a56bdf and 5005dd4502 built them, plus a CI step.
- F:838 "#3653 is a record only; guard.py has no log-only mode": the second half fails. guard.py:2246, 3917 and 3923 already write `noted` lines. The record also offers `ask_command()`, which decision `guards-never-ask` (owner, 2026-11-23 10:49) ended.
- F:843 "#3660 scorer absent": holds on main. It is built on the branch (commit 4c12dccc04).
- Q "#2933 is low value": fails. tests/guard/s25798-page-item-design.py:352 `time.sleep(0.6)` gates a budget verdict, which is a test-practices P5 defect.
- Q "#3380 still needed": fails. merge/merge.py has 0 `priority-rows` hits, and #3337 (the flag's PR) closed unmerged.
- Q "verify owner-override-one-route (#2850)": #2850 closed unmerged on 2026-11-19. Main already has the length form (docs/decisions/owner-override.md:34) and receipt lines (hooks/local_time.py:133-142). #2928 (part 2) is open, `dirty`, and stacked on the closed #2850.
- Q "#2869 partly done", "#2861/#2884 re-scope", "#3319 partly done", "#3370 needed", "#3409 likely drop": all hold (per-item rows below).
- Brief "read each gripe the group names": no gripe names these PRs. The grep of the gripes file returned nothing.

**1. Per item** (real on main / failure class / fix / red test):
- #2851, a pass claim cites its verdict: yes; pass_claim.py is absent from main. Defect. Rebuild from main, using the old diff as input only. Ship the new rule as `noted` lines (see the #3653 row). The cite matches bin/verdict:339 `PASS {name} ({secs})`, with secs from verdict:288 `.1f`s. Red test: test_report_guard cases for the `echo $?` incident (owner, 2026-11-10 17:17), red on main (P2, P3).
- #3244, a "pre-existing" claim names a base run: yes. agents/reviewer.md:73 says the check is unbuilt; lint/report_guard.py has no such check. New check. Rebuild from main (3912 behind) and ship it as `noted`. The debt-file lines it added to docs/debts/notes.md move to docs/notes/<slug>.md (M7). Red test: the PR's 36 report-guard and 19 clause cases, re-run red on main.
- #3339, a fenced Round/Try marker counts for nothing: yes. `marker_scan` at hooks/guard.py:4332 skips no fence; `opens_fence` sits at hooks/shared_names.py:169. Defect (false hits). Rebuild from main (5063 behind). Red tests: a fenced `Round 1 of 3` gets a Sonnet reviewer refused on main. Add a green control: an unfenced `Round N of 3 (fix check)` on any line still counts (GLOSSARY "fix verifier marker"). The debt line in docs/debts/notes.md is deleted when this lands.
- #3656, a check compares guard cases with the base branch: yes, absent from main. Merge main in (checks.yml 43 and hooks/test_guard.py 83 main commits since base). Drop its hand edit of docs/records.md (M7). Then fix-verifier review on the merge. The red run is recorded in its trailers (P2).
- #3653, guard observe mode: record not on main. Stale record to re-point: drop `ask_command()` and point at `guards-never-ask`. Point the mechanism at the existing `noted` calls. Markdown only. It needs a fresh reviewer, because it files an owner ruling (goal v6, 2026-11-17 20:01; the goal text itself is unread here).
- #3370, warn once on a stale cloud snapshot: yes. install.sh has no warning; :1257 is only a comment. Merge main (install.sh 27 and test_install_src.sh 37 main commits). Move its notes-file lines to docs/notes. Red test: its test_install_src.sh cases.
- #2884 with #2861, the limits census: yes. lint/rule_audit.py:47, :57 and :476 still pin counts. There is no "attacker" text left in hooks/guard_env.py, so #2861's comment hunk is moot. Merge main (rule_audit.py has only 2 main commits). Close #2861 after an Explore check of its 4 record lines. Red test: the new move-off-mechanism check. Deleting the count pins needs P9 proof (one mutant per removed case).
- #3319, done_check and ci_only fields: partly real. brief_from_step.py:117-135 reads the fields; skills/roadmap/build.py has no field check, and its row at :2414 is another check. No incident is named, so a guard without one breaks rule `building-guard-needs-incident`. First count the bad fields on origin/roadmap. At 0, close the PR and file a note.
- #2933, a fake clock for the page-item budget case: yes, s25798:352. Defect (P5). Merge main; that file has had 1 main commit. Red test: disable the budget check and only that case fails (recorded in the PR).
- #3660, the review-layer recall eval: yes; the scorer is absent from main. Merge main (checks.yml has 69 main commits since base), then review. Owner pick: page item reviewer-eval-cases, pick a (2026-11-18 11:04).

**2. Lanes:**
- Run first, now: #3653, because it decides how lane A ships. All other lanes except A can run in parallel with it.
- Parallel: #3339; #3370; #2933; #2884; #3319, which starts with a read; and #3656 followed by #3660 in series (both touch checks.yml and test_checks_step_scope.py).
- After #3653 merges: lane A runs #2851 then #3244 in series (lint/report_guard.py and test_report_guard.py). Run it in series with group 7 (Stop-guard noise) too, which edits the same file.
- Each merge follows M3: a clean merge with main's tip, plus a green run or lane-lint PASS.

**3. Owner questions** (none blocking):
- Q1, #3409 (batch macOS jobs on your Mac). It carries out your ruling R58, so dropping it needs your word. #2970 is closed; checks.yml:1861, :1932 and :2194 still run macos-latest; whether the Mac runner is registered is unknown. Options: (a) close it, (b) rebuild it for every PR run. Recommend (a): batch PRs are rarer now that a PR may merge alone (session-tiers ruling, 10:23 CST Nov 20).
- Q2, #2869 (PR ledger round ages). Its finding "72 h stays" contradicts ruling own-572-a, and pr-ledger.md:76 shows that no lane act has a limit. Options: (a) close the PR and drop the step, (b) re-measure and flag at the measured maximum, (c) re-measure and flag at the 90th percentile. Recommend (a). Departs from: the step's own goal of a measured round limit.
- Owner-override-one-route: what is left is the judged `opus` and `?` route and the relay route. Main keeps those forms out (owner-override.md:48). Recommend keeping main's behaviour and having triage fold the step. Departs from: step owner-override-one-route's note.

**4. Close:**
- #3380: it allow-lists a flag that main lacks.
- #2928: superseded on main; its base PR is closed.
- #2861: its comment hunk is moot; fold any remaining record lines into the #2884 lane.
- #2869: if Q2 is (a).
- The roadmap step statuses (owner-override-one-route, base-hash-on-base) are triage's to update. origin/roadmap was last written on Nov 19.

**5. Risks:**
- PR bodies are stale: #3656 and #3660 say "tests only", but both are built. Each lane re-reads its branch, not its PR body.
- #3244, #3339, #3370, #3380 and #2884 add lines to docs/debts/notes.md, which takes deletes only. `check_record_slugs.py:181` (the record-slug check) fails them as they stand.
- Shipping #2851 and #3244 as `noted` lines departs from their review as refusals (the 2026-11-12 coordinator pick). Goal v6 (the newer owner ruling) governs. The review restarts at round 1.
- #2851's claim detector widens the Stop-guard false-alarm area that group 7 is cutting.
- Exact conflicts are unknown. I used counts of main commits on each file as a proxy and did not run `merge-tree`.

**Possible false alarm:** the read-only guard (`readonly-shell-write`) refused a read-only `git show … | python3 … 2>&1`; it seems to have read `2>&1` as a file write. Worth recording with `guard-outcome`.

Files: /Users/shivinate/Developer/claude-settings-consultant-queue.md:109, /Users/shivinate/Developer/claude-settings/hooks/guard.py, /Users/shivinate/Developer/claude-settings/lint/report_guard.py, /Users/shivinate/Developer/claude-settings/docs/decisions/guards-never-ask.md, /Users/shivinate/Developer/claude-settings/docs/decisions/owner-override.md