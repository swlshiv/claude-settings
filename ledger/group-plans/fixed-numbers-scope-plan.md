# Fixed numbers: where the line sits (brief, then plan)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; `git fetch -q origin main`, then `MSYS_NO_PATHCONV=1 git show origin/main:<path>`). Read docs/map/ first.

Prior work, read whole first (outside the repo): C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\fixed-numbers-plan.md (the census of about 480 sites and the approved route 45a) and fixed-numbers-plan-refuter.md in the same folder.

The owner's words, each with its time (US Central, 2026):
- Nov 11 12:54, docs/plans/restart-plan.md lines 804-818 (R37): the census covers "every fixed number that refuses or fails".
- Nov 12 12:54, docs/concepts/guard-overrides.md line 56: "isn't all four parts overkill; you're taking my ruling no hard fixed numbers too broadly and seriously...".
- Dec 2 10:27: "the only fixed nubmers i want anywhere like time/size/etc are for outsiders enforcement on us, for example the amount of tokens a sesison will read in a handoff, the duration a check needs to be to not time out on another platform, etc, i never wanna be the imposer of any of them, and i only want to oblige to the ones that need them and i want them clearly noted in one referenceable area so they can be changed in one spot and others just point to it yanno? (ig glossary?)"
- Dec 2 11:25: "ok 45a is approved then".
- Dec 2 12:06, on the option "only numbers that stop, refuse, fail or cut a run": "id use/include the words alter/affect a run too ? but yea prose numbers were a bit too broad i remember last time u thought a number couldn't eixst anywhere  even if it wa slike the page telling me this question is 5 days old -- if u need a planner to set this delineation more clearly for  u to then execute on that is allowed"

Task: set the line between a number the ruling covers and one it does not, so a lane can build 45a without guessing.
1. State the test in one or two plain sentences, using his words (stop, refuse, fail, cut, alter, affect a run). Say what "a run" covers here (a tool call, a hook, a test or lint run, a CI job, a merge, a session).
2. Sort the census's classes of sites into IN, OUT and BORDERLINE with the test, each class with two or three real examples as file and symbol read on main. Cover at least: caps and timeouts; retry counts and waits; size limits that refuse a write; thresholds that turn a pass to a red; thresholds that only change a label or a row to "unknown" or "stale"; ages shown on a page; numbers in prose, records and tests; numbers an outsider sets.
3. For each BORDERLINE class give a recommended side and the one question for the owner if it stakes his goal. Add nothing beyond his words: where the words do not decide, say so.
4. Say what the lint (lint/find_time_pinned.py, to be extended) can decide by itself and what needs a marker in the code.
5. Counts: about how many of the census's sites fall on each side. Say "unmeasured" where you did not count.

Report at most 40 lines: the test, the sorted table, the borderline picks with questions, the lint note, the counts.

## Plan, word for word

The line is what a number makes our code do, not what the constant is called. The same name, `STALE_DAYS`, falls on both sides: merge.py:7512 holds a PR, skills/roadmap/build.py:183 only adds a row. Read on origin/main `ec852c72db`. No edits.

**Premises**
- P1 [notes] The Dec 2 words (10:27, 11:25, 12:06) and 45a approved. Source: brief. NO HOME YET. Holds, unchecked.
- P2 [read] R37 covers "every fixed number that refuses or fails" and retires each one "the owner did not rule" (docs/plans/restart-plan.md:815-816). Holds.
- P3 [read] Nov 12 "too broadly" (docs/concepts/guard-overrides.md:56). Holds.
- P4 [read] The census has about 480 sites (fixed-numbers-plan.md:34). Partly fails: the refuter corrected the CI caps and the prompt-hook source. Counts, retries and ages sit inside two families of about 140 each.
- P5 [read] The prior plan's Input Needed 2 says "ages that classify cut no run". **Fails.** merge.py:7782 parks a draft "red until it gets one" and :7513 lists `parked` as a hold label. janitor/sweep.py:680 needs only 1 h of quiet on a tree.
- P6 [read] lint/find_time_pinned.py scans test files only (its docstring). Holds.

**The test.** A number is IN when our code uses it to stop, refuse, fail, cut, or otherwise alter or affect a run: whether the run starts, goes on, passes, or what it decides. It is OUT when it only changes what a person reads, and nothing downstream reads that output to stop, refuse or hold. "A run" means a tool call and its guard, a hook, a model judge call, a test or lint run, a CI job or step, a merge, and an agent or session (a Stop block, a check-in demand). For an IN number, 45a applies: an outsider's number goes to the one home, and one of ours is removed.

| Side | Class | Examples (file:line symbol) |
|---|---|---|
| IN | Caps and timeouts | settings.json:288 guard `timeout` 60; guard_merge.py:480 READY_HOOK_BUDGET; merge.py:2711 LINT_SECONDS |
| IN | Retry counts, waits that give up | bin/mail:20 TRIES; hooks/lease.py:58 FETCH_TRIES; hooks/mail.py:44 BASELINE_RETRY_SECONDS (gives up with exit 2) |
| IN | Size limits that refuse | reread_check.py:109 HANDOFF_MAX_TOKENS (refused at guard_handoff.py:286); guard_stream.py:973 SLEEP_LIMIT (refused at :1215); find_time_pinned.py:96 MAX_BYTES (file unread, exit 2) |
| IN | Thresholds that turn a pass red, counts too (R37's 30-word cap was a count) | guard_move_proof.py:82 IMPORTTIME_MAX_RATIO (:624); check_list_lines.py:59 LIMIT 8; rule_audit.py:105 RULE_FLOOR |
| IN | A label or state that code reads to hold or demand | merge.py:7512 STALE_DAYS 14; stall_watch.py:206 AGENT_LONG (Stop demands a check-in); combine_train.py:78 LOAD_LIMIT |
| IN | Cuts of what a judge or guard reads ("alter") | question_form.py:2252 CANDIDATES_CAP; override.py:177 SCOPE_CONTEXT_CHARS; guard_frozen.py:1863 _SCRIPT_READ_LIMIT |
| IN | Numbers an outsider sets | ci_wait_cap.json cache_lifetime_seconds; merge.py:3148 360 (GitHub, by a comment only); reread_check.py:110 READ_CAP_TOKENS |
| OUT | Cuts of display text | precompact_handoff.py:1195 OWNER_LABEL_CHARS; ci_wake.py:63 MAX_DETAIL; mail.py:42 BODY_LIMIT |
| OUT | Labels or rows only a person reads | roadmap build.py:183 STALE_DAYS 5 (an upkeep row, :36-38); case_times_report.py:31 FLAG_FLOOR_S |
| OUT | Ages shown on a page | skills/waiting-page/page.html:1235 `span` ("5 days"); page.html:3916 the five-day strip |
| OUT | Prose, records, test data | measured readings and dates in records; test_report_guard.py:4923 `{"max_words": 5}`. Prose that restates an IN number points to its home row ("others just point to it") |
| BORDER | B1 Pacing that never ends a wait | ci_wake.py:59-60 BACKOFF_FLAT/CAP; agent_end_reap.py:88 LOG_RETRY_SECONDS |
| BORDER | B2 Numbers the owner picked | guard.py:2239 REVIEW_POLICY_CAP 3; brief_from_step.py:35 DEFAULT_CAP 25 (no check enforces it: one grep found none); handoff 10,000; _nowindow.py:35 HANG_SECONDS_DEFAULT; the stopgap job caps |
| BORDER | B3 Margins under an outsider number | export_page.py:153 BATCH_BYTES 900000 (under "about 1 MB"); ci_wait_cap.json cap_minutes 55 (under the 60-minute cache) |
| BORDER | B4 Cleanup and retention | sweep.py:680 STRICT_IDLE_SECONDS; bin/ci-job:1618 LOG_KEEP; lint/_test_temp.py:26 MAX_AGE |
| BORDER | B5 Time caps in tests | 428 test `timeout=` literals; `--check` never fails a wait-cap (owner item 345) |

**Borderline picks**
- **B1: recommend OUT.** It changes when a run acts, never whether. His Nov 12 "too broadly" fits this. No question.
- **B4: recommend IN where the cleanup can remove a live run's state** (janitor idle trees), **OUT for log trims.** The words do not decide this. No question: the prior plan already gives it holder liveness as the replacement.
- **B5: recommend IN, with item 345 and the hang-stop decision (docs/decisions/hang-stop.md:25) keeping them until the hang stop covers each one.** No new question.
- **B2: the words do not decide.** R37 retires only numbers he did not rule. Dec 2 says "never wanna be the imposer of any of them." The handoff 10,000 reads both ways: on Dec 2 he gave handoff tokens as an outsider example, but precompact-handoff.md:83 shows it as his own measured pick.
  - Q: "Do numbers you picked yourself (3 rounds, the 25-line report cap, handoff 10,000, the 600 s hang window) stay as rows marked owner-picked, or go like ours?"
  - Recommend: keep them as owner-picked rows.
- **B3: the words do not decide.**
  - Q: "Is a safety margin under an outsider number (900 KB under 1 MB, 55 minutes under 60) obliging or imposing?"
  - Recommend: obliging. The row holds the outsider's value, and the margin is worked out from it in one place.

**The lint (extend lint/find_time_pinned.py to non-test code)**
- **It can decide alone, through `ast`, YAML and JSON:**
  - a `timeout=` argument, a workflow `timeout-minutes`, a settings.json hook `timeout`;
  - a literal compared with a clock difference or a `len()` when that branch raises, exits or refuses;
  - in a capped wait loop, the cap is IN and the sleep's own number is pacing.
- **It needs the keep marker** (a comment with a non-blank reason, as today; the prior plan's name is `fixed-limit-ok`):
  - a flow that crosses functions (STALE_DAYS, then a label, then a hold);
  - whether a cut feeds a decider or only the display;
  - who imposes a number. A home row with no outsider, source and date is refused, as the refuter asked.
- **Run it on added lines only**, through the existing `--check --base` mode, so the old sites need no markers yet.
- **Blind spots:** shell (hooks/session_start.sh) and page.html JS. The page ages there are OUT anyway.
- This report plans no test. The lint's build lane uses test-practices P2 (red first on a named old commit, through `bin/red-run`) and P3 (a red counts only for its named cause). It needs no merge-practices item.

**Counts** (census units, not my grep; approximate)
- **IN, certain: about 216.** 39 hook timeouts, about 30 budgets, 62 CI caps, 64 inline `timeout=`, 6 hang window, 1 merge config, 14 outsider.
- **The two families of about 140, by a one-in-three sample of 45:**
  - size and count: about 60 IN, about 50 OUT, about 30 border or unknown;
  - time: of my 369 named Python constants, 64 are timeouts or budgets (IN), 14 are pacing (B1), 3 are retry counts (IN); the ages are unmeasured, because the name match was noisy.
- **B5: 428 test literals.**
- **Not counted:** shell, page JS, and prose copies.

Files: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\fixed-numbers-plan.md and fixed-numbers-plan-refuter.md in the same folder; C:\Users\ShivamSemwal\Clones\claude-settings\lint\find_time_pinned.py.
