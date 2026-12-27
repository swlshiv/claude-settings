# Lane ci-caps-and-scope: what each finished stage returned

In order: plan, refuter, red tests, build, review, fix tests, fix, fix check, as far as the lane came.

## Stage 1

### plan
PLAN lane/ci-caps-and-scope. Land BOTH parts. Read at origin/main a1e06d3bc9; the main files are unchanged at 1b8658fd29. Prototype run read-only on the six clones. "cp" = lint/compliance_probes.py.

PREMISES
- P1 [read] ci reads only `timeout-minutes`: HOLDS (cp:4351 ci_hang_stop, cp:4259).
- P2 [read] ci_items judges only draft and merge_group runs: HOLDS (cp:4058).
- P3 [notes] "Hits: none" for a `timeout` command (Holes 44, 88): FAILS. banchi checks.yml:886 has `timeout -k 5 130 sh -c '...apt...'`.
- P4 [notes] ios-adblock and degen default the flag to true: HOLDS. Neither checks.yml has a push or schedule trigger, only workflow_dispatch; same for home and q_max. So a push/schedule-only read judges just banchi and mailaudit.
- P5 [read] "a failed scope job must run the check" (ci-hygiene step 3): HOLDS as text, FAILS as a strict test. 16 child jobs read a flag with no status function, and in all 16 the rollup needs the scope job, so the run is red anyway. Audit item 12 calls that no finding, and scope_narrowing (cp) accepts it too.
- P6 [read] globalTimeout: falls on the CAP side. Decision time-limits-end-hangs-only: a run stops on a hang, a named event or a fixed limit, and "a number the repo picks for itself is not a fixed limit". test-practices P5 (per-test or per-suite limit is a hang guard) is a coordinator pick of Nov 7, older than the owner's Dec 13 and 14 rulings. It keeps `timeout`, `expect.timeout` and suite limits in shape; globalTimeout ends the whole run.
- Simpler route: no shell interpreter. Read the flag's default plus one-line event tests. The prototype then leaves 0 unknowns in six children.

ACT 1. Red tests (test-author), lint/test_compliance_probes.py, two classes on ChildCiSteps, after ChildCiHangStop. Practices P2, P3, P4, P11, P12. Red on a1e06d3bc9 through bin/red-run. No existing case covers either (closest: test_a_time_cap_is_a_gap_at_its_line).

Class ChildCiCommandCaps. Red (gap):
- `timeout 600 npm test`; `gtimeout 60 make x`; `sudo timeout -k 10 100 x`; `/usr/bin/timeout --signal=KILL 30 x`; `timeout "$LIMIT" x`; `timeout 5m \` + next line
- inside `$(...)`, `if ...; then`, a case arm, `f() { ...; }`, `bash -c "..."`, after a lone `&`
- `echo '/* // #'; timeout 9 x` and `echo '<p>Don'\''t</p>'; timeout 9 x`
- in a tracked script the step calls: `bash tools/a.sh`, `./tools/a.sh`, `working-directory:`, a quoted path with a space
- in a local action's run step
- `globalTimeout: 60 * 60 * 1000` in playwright.config.ts; `npx playwright test --global-timeout=600000`
Unknown: a called script that is not UTF-8; `globalTimeout: LIMIT`.
Controls (pass): a comment; `echo "timeout 5 x"`; a step name; a heredoc body; `git commit -m "timeout 5 x"`; `command -v timeout`; `timeout --version`; `timeout 0 x`; `curl --max-time 20`; `pip install --timeout 60 x`; warm-up `timeout 60 bash -c 'until curl -sf URL; do sleep 1; done'`; an empty script; an uncalled script with a cap; Playwright `timeout:` and `expect: {timeout}`; `globalTimeout: 0`; globalTimeout in `//`, `/* */`, a string and a multi-line template literal.

Class ChildCiScopeFlag (item `scope-flag`; events push, schedule, workflow_dispatch). Red:
- step `if: needs.s.outputs.full == 'true'`, output step has `if: github.event_name == 'pull_request'`: gap
- same, written only inside `if [ "$EVENT" = pull_request ]; then`: gap
- `full=false` at the top, true only in the pull_request branch: gap
- the test in a job-level `if:`: gap
- same through job `env: WORK`: gap
- `!cancelled()` job whose step skips when `s` fails, rollup lacks `s`: gap
- flag set by `python3 pick.py`: unknown
Controls (pass): `!= 'false'`; `|| github.event_name != 'pull_request'`; `full=true` default with a diff that sets false; event if-chain with `else` true (home's printf form); `full=false` in an explicit push branch (mailaudit); WORK with `result != 'success' ||`; `&& matrix.shard == 1`; `&& steps.c.outputs.cache-hit != 'true'`; q_max's partner step `tests == 'false' && readers != ''`; a step off by event name; failed scope with the rollup needing it; a job the rollup does not need; only checkout/setup steps gated; a workflow with none of the three events.

ACT 2. Builder, part 1, cp beside ci_hang_stop.
- `ci_command_caps(script)` -> capped commands. Reuse _substitutions, strip_heredoc_bodies, split_segments, _ampersand_split, segment_tokens, _walk_wrappers. It does not know `gtimeout`, and a `$VAR` duration does not unwrap: test the word itself. A cap needs a duration operand that is not 0 AND a command after it. Strip a case-arm or function head. Follow nested_script once. Excuse an inline until/while loop that sleeps (warm-up).
- `ci_called_scripts(step, files)` -> tracked shell scripts named directly (interpreter operand, `.`/`source`, or a path; ci_folder for the folder). One level.
- `ci_run_caps(root)` -> tracked playwright*.config.*, one regex pass over strings, templates and comments.
- Calls: the step loop of ci_hang_stop, the step loop of ci_local_actions, one line in probe_ci. Grep the tests for the old pass text before changing it.
Texts (item hang-stop):
 gap: "job J: step S: `CMD` caps its total time; delete `timeout` and its number: the hang stop ends a hung step (FILE)"
 gap: "job J: step S runs SCRIPT, where `CMD` caps its total time; delete `timeout` and its number: the hang stop ends a hung step (SCRIPT)"
 unknown: "job J: step S runs SCRIPT, which cannot be read as UTF-8 (SCRIPT)"
 gap: "`globalTimeout` caps the whole test run; delete it and keep `timeout`, the limit of each test (CONFIG)"
 gap: "job J: step S: `--global-timeout` caps the whole test run; delete the flag and keep `--timeout`, the limit of each test (FILE)"
 unknown: "`globalTimeout: VALUE` is not a number that can be read; delete it (CONFIG)"
 pass: "each `run:` step runs under hang-shell, each checkout has a silence stop for git, and no job, step or command caps its time"
CMD is one line, 60 characters at most.

ACT 3. Builder, part 2, inside ci_items, needed jobs only (so a deploy workflow such as banchi's demo.yml is never judged).
- Use `CiWorkflow(flow.text, unlabeled=True)`, so step_if expands `env.`. New method `CiWorkflow.flag_skips(job, event)`; skip ci_light_step(step, False, skipped=True).
- Per step: (a) every flag "" -> runs: pass. (b) flags tested `== 'true'` set to 'true', the rest "" -> does not run: not flag-gated, pass. (c) otherwise judge each such flag. Follow `steps.S.outputs.X` and `env.X` through their env test with ci_eval; read a `matrix.` comparison as true.
- New `ci_flag_default(step, output, event)`: keep only the taken arm of one-line `[ "$EVENT" = x ]` chains (`||` allowed); any other block, a multi-line `if` too, is unread, and the assignment above it is the default. Answers true, false by default, false by event branch, empty, or None. Empty = the writing step skips, or no write is left. A script with no GITHUB_OUTPUT text = None.
- Failed scope: judge only where the rollup does not need the scope job.
Texts (one line per job and flag, events joined by "and"; EVENT = "a push", "the daily run", "a hand-started run"; REF = needs.s.outputs.x):
 gap: "job J: step S skips on EVENT: `REF` is empty there; write that test as `(REF == 'true' || github.event_name != 'pull_request')` (FILE)"
 gap: same with "is 'false' there by default"
 job-level: "job J skips on EVENT: ..."
 unknown: "job J: step S may skip on EVENT: what sets `REF` cannot be read; write that test as `(REF == 'true' || github.event_name != 'pull_request')` (FILE)"
 gap: "job J: step S skips when job s fails, and all-jobs-passed does not need s, so that check stays green; add s to its `needs:` (FILE)"
 pass: "no scope flag turns a check off on a push, a daily run or a hand-started run", plus "; the scope script itself turns off on a push: X, Y" where it does.
The item is `scope-flag`, not `scope-skip`: `scope-skips` is the rollup's input.

ACT 4. Records.
- Module docstring: ci section, both reads and the "not read" list.
- probes.md:38: add `scope-flag` to the item list (else incomplete); one sentence each in the hang-stop and queue paragraphs near :379. SKILL.md: no sentence becomes false.
- docs/debts/child-ci-time-caps.md Retire: "class `ChildCiCommandCaps` in `lint/test_compliance_probes.py`". docs/debts/child-ci-scope-if.md Retire: "class `ChildCiScopeFlag` ...". Keep the Holes lines; What says what stays unread.

ACT 5. Proof, through verdict: both classes, then ChildCi, ChildCiHangStop, ChildCiSharedWiring; `ci` on the six clones and on claude-settings.

EXPECTED HITS (prototype, 364 run steps, 30 called scripts, 3 Playwright configs)
- banchi: hang-stop 1 gap, checks.yml:886, TRUE hit: it cuts a slow healthy download. apt's own `Acquire::http::Timeout=20` already ends a silent connection, so deleting `timeout -k 5 130` is the fix. scope-flag: pass (design-check fail-safe, zizmor defaults true).
- mailaudit: part 1 adds none (its `timeout-minutes` gaps stand). scope-flag: pass; push off by its own script (screens, native), schedule and dispatch true.
- home: pass (web, ios true in the else arm; addon `!= 'false'`).
- ios-adblock: pass (macos defaults true, 17 steps, :55 included).
- degen: pass (py, app, jd default true, :267 included).
- q_max: part 1 adds none; scope-flag pass (`!= 'false'`).
Part 2: 0 false alarms, 0 unknowns. So hole 38 needs no hand row.

DEPARTURES TO NAME
- workflow_dispatch is judged too (step 19 names dispatch; the only event of four children).
- Failed scope is narrower than step 3's letter (P5: 16 of 16 would be false alarms).
- Playwright configs are read, beyond the brief's cost line: one tracked file each.

RISKS
- banchi record D136-suite-sharded-never-widened says the two 130 s tries "are a retry, not a cap". That is a session's reading in the child, against hang-stop. The gap is right by the decision, but banchi's record and line change in banchi's own lane. Tell the coordinator.
- Not read, stated in the docstring: caps in make recipes, npm scripts, Python or Node `timeout=`, scripts called by scripts. A tracked-file grep found none in the children's Makefiles or package.json.
- An explicit push or schedule branch that sets false passes and is shown. A child could misuse it on the daily run.
- lane/suites-run-cases adds its probe near GROUPS, no overlap. lane/rollup-wiring-strict is not on origin: overlap unknown. Keep edits to one call line in ci_items and one in probe_ci.
- New pass lines may meet exact-output pins in other suites: unknown until Act 5.

## Stage 2

### verdict
HOLDS WITH CHANGES

### changes
1. Act 3, rule (b): drop the test "flags tested == 'true' set to 'true', the rest empty". A step is "not flag-gated" only when it stays off for every value its flags can take except an exact 'false'. Take those values from the literals in the `if:`, as ci_eval already does (cp:2746). Add red cases: `suites == 'all'`; `code == 'true' && (suites == 'all' || contains(suites, ' x'))`; a bare `needs.s.outputs.full`. Keep q_max's partner step as a pass control.
2. Act 3, rule (a): "every flag empty -> runs: pass" must not end the read. If the scope script is read to give the skipping value by default on the event, it is a gap, also under `!= 'false'` and `skip != 'true'`. If the script cannot be read, `!= 'false'` stays a pass (q_max's `node harness/ci-changes.mjs`), and the pass line says the script is not read. Red case: `full=false` at the top, true only in the pull_request branch, step `if: full != 'false'`.
3. Act 3: an explicit branch that sets the flag false on `schedule` is a gap, not a shown pass. Only the push branch may pass and be shown (mailaudit). Add the red case.
4. Act 3: an `if:` that holds a scope flag in a form ci_eval cannot read, such as `fromJSON(needs.s.outputs.full)`, is unknown with the clearing edit. The plan gives no grade for it.
5. Act 2, called scripts: a cap on one case inside a called test file is a hang guard (test-practices P5), not a gap. In a script that TEST_PATH (cp:359) matches, report a gap only when the capped command itself tests or builds (ci_hit_heavy). Controls: `timeout 60 bash ./install.sh` and `timeout -k 5 30 sh -c "$fn"` in a test script. Red case: `timeout 600 npm test` in a test script.
6. Act 2, warm-up excuse: also excuse a `timeout` probe inside a loop that sleeps (`for ...; do timeout 2 bash -c '</dev/tcp/...' && break; sleep 1; done`). Withdraw the excuse when the loop body tests or builds (`timeout 600 bash -c 'until npm test; do sleep 5; done'`). Add both cases.
7. Act 2: do not write `ci_called_scripts`. Reuse `relative_scripts(command, files, folder)` (cp:2089) and keep only its shell scripts. Turn its CannotRun into this item's unknown, because its text names a hook command.
8. Act 2, `ci_run_caps`: do not write a new regex pass over JavaScript strings, templates and comments. Mask with `mask_js` (lint/find_time_pinned.py:1150) or `js_code_only` (lint/check_agent_models.py:351). Both keep offsets, so the value is read from the raw text.
9. Expected hits: add claude-settings. Today's plan text would flag hooks/test_install_windows.sh:71 (called at checks.yml:4361) and hooks/test_install_src.sh:4829 (called at checks.yml:2966 and later). After change 5 both must pass; judge each remaining line by hand in Act 5.
10. Docstring "not read" list: add scripts named through a variable (`$GITHUB_WORKSPACE/x.sh`, `$GITHUB_ACTION_PATH/x.sh`) and a cap held in a variable (`$TMO cmd`).

### why
No extra parts in the input. Read at origin/main 1b8658fd29; lint/compliance_probes.py ("cp") is unchanged since a1e06d3bc9.

PREMISES
- P1 holds: cp:4351 reads only `timeout-minutes`.
- P2 holds: ci_items (cp:4058) judges draft and merge_group runs only.
- P3 holds as stated: banchi checks.yml:886 has `timeout -k 5 130 sh -c`. It is the only cap command I found in the six clones' workflows. The shell-script hits are mailaudit docs/plans/cloud-setup.sh and home addon/adlist-publish/run.sh; I did not trace whether a workflow calls them.
- P4 holds: checks.yml in home, ios-adblock, degen and q_max has only workflow_dispatch.
- P5 holds in the code: scope_narrowing (cp:3503) accepts a needed scope job. The count of 16 jobs is not re-counted. The narrower read of a failed scope job is fair and is named as a departure.
- P6 holds: decision time-limits-end-hangs-only says a number the repo picks is no fixed limit, and it removed the default mutation suite limits on the owner's word. The debt child-ci-time-caps names `globalTimeout` as a breach. No clone has one.
- "0 false alarms": fails for claude-settings, which the plan runs in Act 5 but leaves out of the expected hits. Unproven for the clones, since I did not rerun the plan's prototype.

BREACHES THE PLAN LETS PASS (run against the real ci_eval, push event)
- `suites == 'all'`, `mode == 'full'`, a bare flag, and claude-settings' own `code == 'true' && (suites == 'all' || contains(...))` are all False under rule (a) and False under rule (b). So the plan calls them "not flag-gated" and passes them with no line. That is exactly hole 38.
- `full != 'false'` is True with an empty flag, so rule (a) passes it. With a script that defaults the flag to false it is False on a push, so the suite is skipped while the plan prints "no scope flag turns a check off".
- The plan admits that an explicit `schedule` false passes. The brief names the daily run as the breach. ci-hygiene step 19 allows a narrowed push only with a daily full run behind it, and nothing stands behind the daily run. In the scope scripts I read (mailaudit, home) no schedule branch sets false.

FALSE ALARM
I ran a prototype with the plan's own helpers on the scripts the parent's CI calls. It hits hooks/test_install_windows.sh:71 and hooks/test_install_src.sh:4829. Each bounds one test case, and the second is written "under a hang guard, so a walk that never ends reads as rc 124". The brief says a per-test limit stays in shape. The plan's printed edit would also be wrong there: the hang stop does not end a busy loop (decision hang-stop), so the step would run to GitHub's 360-minute limit. A child with a shell test suite meets the same alarm.

ONE HOME
relative_scripts already resolves `bash x`, `./x`, `. x`, `cd sub && ./x`, a quoted path with a space, `$(...)`, `if ...; then` and `bin/verdict sh x`; I ran each. Two offset-keeping JavaScript maskers exist already.

SIMPLER ROUTE
None reaches the full outcome. Changes 1, 7 and 8 each remove code from the plan. Landing part 1 alone is not called for, because part 2's misses are fixable.

CARRIED OUT OF THE LANE
- banchi's record D136 says the two 130 s tries "stay" and are "a retry against a slow server, not a cap". The gap is right by hang-stop, and the plan sends it to the coordinator correctly.
- degen's own `timeout_wrappers` (tests/scripts/test_checks_rollup.py:46) becomes a second reader of the same rule. Name it in the report; do not touch it.

UNKNOWN
Overlap with lane/rollup-wiring-strict, and exact-output pins on the hang-stop pass line in other suites. A grep of lint/ and skills/ found that line only at cp:4991.

## Stage 3

### head
6faf35f5bef24635ff6e205937723ba08b35c72e

### report
Done
BUILT: red tests, commit 6faf35f5be, pushed to lane/ci-caps-and-scope. Worktree /home/user/claude-settings/.claude/worktrees/wf_02d17ec7-241-3; file lint/test_compliance_probes.py (+274, new classes before ChildCiEditedTests). Both tagged new (item-search found no case).
Red on 1b8658fd29 (red-run, class assert): 15 tests, 58 subtest failures, 0 errors; check_red_run rc=0. All CommandCaps pass controls are green there. All ScopeFlag controls are red there (no `scope-flag` item yet). No mutant run: the builder's code does not exist.
Builder contract:
1. hang-stop gap: the line holds "caps", the job, the command text (e.g. `timeout 600 npm test`, `timeout 5m`), and the file, called script or action.yml. Playwright: "`globalTimeout`" + config name; "`--global-timeout`" (= and space forms) + job + file.
2. hang-stop unknown: a non-UTF-8 called script; "`globalTimeout: LIMIT`"; a step script that does not parse (`bash "tools/a.sh`).
3. Pass: a heredoc with a lone quote; `timeout 0`; warm-up and probe loops that sleep; `timeout 60 bash ./install.sh` and `timeout -k 5 30 sh -c "$fn"` in tests/run.sh. Gap: `timeout 600 npm test` there, and `timeout 600 bash -c 'until npm test; ...'`.
4. `scope-flag` gap: "job reads" (job-level: "job reads skips"), "needs.s.outputs.X", "!= 'pull_request'", "a push", "the daily run", "a hand-started run" on one line. Failed scope: "job s fails", "does not need s". Unknown (`python3 pick.py`, `fromJSON(...)`): job, REF, "!= 'pull_request'".
5. Pass lines: a push branch that sets false holds "turns off on a push" and "full"; an unread script under `!= 'false'` holds "not read".
6. The if-chain control and mailaudit/home use one-line `[ ]` tests with multi-line bodies, `elif` and a nested `if` inside. ci_flag_default must read these arms, or home fails; the plan's "multi-line if is unread" covers this wrongly if read that way.
Deviations: cheap-lints --diff origin/main showed no fail, but 20 of 53 checks were unknown (ci-job printed no line). ScopeFlag cases judge only the `scope-flag` lines (and "ci: out" on a gap): `queue-ready` is unknown on any output-gated step in these fixtures.
Next: builder, Acts 2-4.

### unknown
[
 "cheap-lints: 20 of 53 checks unknown, mostly 'ci-job printed no line'",
 "Whether the new item's pass lines break exact-output pins in other suites (plan Act 5)"
]

## Stage 4

### head
bfe8c15fc3cf6f6b9fe70c727c1990d1c8b30bb2

### report
Done
- BUILT: both parts and the records, commit bfe8c15fc3, pushed to lane/ci-caps-and-scope. Worktree /home/user/claude-settings/.claude/worktrees/wf_02d17ec7-241-4. An earlier run of this task had committed it here without pushing; I checked it and added no commit.
- Files: lint/compliance_probes.py (ci_scope_flags and ci_run_findings groups, with their calls in ci_items, ci_local_actions, ci_hang_stop and probe_ci; docstring), skills/compliance-check/probes.md, docs/debts/child-ci-time-caps.md and child-ci-scope-if.md.
- Checks: 141 tests in the ChildCi* classes, 140 pass, including ChildCiCommandCaps, ChildCiScopeFlag and ChildCiHangStop; 1 fails (below). cheap-lints --diff origin/main: no fail, 26 of 53 pass, 27 unknown.
- Six clones: scope-flag passes on all. New cap hit only in banchi checks.yml, `timeout -k 5 130 ... apt` (true hit: delete it; banchi's own lane, tell the coordinator). The other ci gaps are not from this change's command reads.
- This repo: ci is unknown, as draft-skip and queue-ready already were. scope-flag adds 82 unknown lines, because it does not read the called ci-scope.sh.
Deviations
- TEST CHANGE NEEDED, so CI will be red at this head: ChildCi.test_a_narrowing_that_an_empty_or_unmade_scope_answer_would_skip_stays_unknown, case 'an empty output skips it'. It expects unknown; ci now reads out. Class (a): queue-ready stays unknown, but the fixture's rollup lacks `scope`, which the brief's failed-scope case makes a gap. Fix: give that case needed=True, or expect out.
- As planned: workflow_dispatch is judged too; a failed scope job counts only where the rollup does not need it; Playwright configs are read.
- The branch is behind origin/main (d52922f15a); a trial merge was clean, and I did not merge.
Next
- Test-author re-points that case, then review.

### unknown
[
 "27 of 53 cheap-lints checks printed no verdict (Map check, Red-run trailer and Scanner trap suite among them)",
 "Whole lint/test_compliance_probes.py and other suites not run: left to CI",
 "Merged-with-main behaviour untested (only a clean trial merge)"
]

## Stage 5

### head
bfe8c15fc3cf6f6b9fe70c727c1990d1c8b30bb2

### verdict
FAIL

### findings
[
 {
  "gap": "F1 [Important] Tests: the branch's own suite is red (round 1 of 3, claude-sonnet-5-6)",
  "file": "lint/test_compliance_probes.py:3125-3138",
  "problem": "ChildCi.test_a_narrowing_that_an_empty_or_unmade_scope_answer_would_skip_stays_unknown, case 'an empty output skips it', fails at this head (red-run class assert). It expects `ci: unknown` and reads `ci: out`, from the new scope-flag failed-scope gap. CI will be red.",
  "fix": "Test-author re-points it (class a): give the case needed=True, so it still tests that queue-ready stays unknown.",
  "blocks": true
 },
 {
  "gap": "F2 [Important] other (false alarm): an `||` chain with a second test is dropped",
  "file": "lint/compliance_probes.py:4171 (ci_written_flag)",
  "problem": "`full=false; if [ \"$EVENT\" != pull_request ] || [ -z \"$BASE\" ]; then full=true; fi` gives 'false' on push and schedule. The group says gap: `needs.s.outputs.full` is 'false' there by default. The script sets true on those events. The early-exit form (`then echo full=true; exit 0; fi`) is the same false gap. The one-line `[ ... ] || [ -z \"$BASE\" ] && full=true` also reads 'false'. The cause is that `known` needs all(tests), even when only `||` joins them. The plan says `||` chains are allowed, and this shape is normal.",
  "fix": "In an `||`-only chain, the condition holds when any known event test holds. It is unread only when no known test holds and one is unknown. Add the case as a pass control.",
  "blocks": true
 },
 {
  "gap": "F3 [Important] other (wrong pass): the warm-up excuse covers any command not read as a test or build",
  "file": "lint/compliance_probes.py:4807-4819 (ci_command_caps)",
  "problem": "These all return no cap: `for i in 1 2 3; do timeout 600 npm ci && break; sleep 5; done`; `... timeout 300 git fetch origin main ...`; `... timeout 130 sh -c \"apt-get update && apt-get install -y make\" ...`; `... timeout 600 docker pull img ...`; `... timeout 1200 make check ...`; `... timeout 600 ./scripts/e2e.sh ...`; `while ! timeout 60 npm ci; do sleep 5; done`. A retried capped download is the normal spelling, and is the banchi hit (a cap that cuts a slow healthy download) with a sleep added. The refuter's change excused a `timeout` probe. This excuses every non-heavy command.",
  "fix": "Excuse only a server probe in a sleeping loop (curl, wget --spider, nc, /dev/tcp, pg_isready and the like, direct or inside sh -c). Add `npm ci` and `./scripts/e2e.sh` retry loops as red cases.",
  "blocks": true
 },
 {
  "gap": "F4 [Important] Silent failure: a command that does not parse in a called script passes",
  "file": "lint/compliance_probes.py:4874-4876 (ci_run_findings)",
  "problem": "`if words is None: continue`. A called script holding `echo '<p>Don'\\''t</p> # //'` then `timeout 600 npm test` yields only [(None, False)] from ci_command_caps (run at this head), so hang-stop passes. In a `run:` step the same input is unknown. The common brief says: a read that cannot run is unknown, never a pass. The same quote form also shows that `uncommented` cuts at `#` after `'\\''`.",
  "fix": "Report unknown for the script when the unread text holds `timeout` (or for any unread command), and add that case.",
  "blocks": true
 },
 {
  "gap": "F5 [Nit] other (wrong pass): wrappers and shell flags that are not read",
  "file": "lint/compliance_probes.py:4759-4769 and the relative_scripts reuse near 4862",
  "problem": "`xvfb-run -a timeout 600 npm test`, `stdbuf -oL timeout 600 npm test` and `bash -euo pipefail -c \"timeout 9 x\"` give no cap. `bash -euo pipefail tools/a.sh` and `xvfb-run -a tools/a.sh` do not follow the script, and hang-stop passes. None of these is in the docstring's 'not read' list.",
  "fix": "Teach the shared wrapper and script-operand readers these forms, or name them as unread.",
  "blocks": false
 },
 {
  "gap": "F6 [Nit] other (false alarm): a skipped block that sets true still reads as 'false by default'",
  "file": "lint/compliance_probes.py:4129-4244 (ci_written_flag)",
  "problem": "`full=false; case \"$EVENT\" in pull_request) ... ;; *) full=true ;; esac` is a gap on push, schedule and dispatch. So is `if [ \"$GITHUB_REF\" = refs/heads/main ]; then full=true; fi` on push. The plan allows this reading, but the line states a value the read did not establish.",
  "fix": "When a skipped block assigns the flag or its source variable, grade unknown, not gap.",
  "blocks": false
 },
 {
  "gap": "F7 [Nit] Scanner tests: ChildCiScopeFlag has no scanner cases",
  "file": "lint/test_compliance_probes.py:4628",
  "problem": "ci_written_flag scans shell text. No case has a comment opener inside a string, a lone quote in text, or a multi-line string. A single probe of openers and a lone quote read correctly. A multi-line quoted string whose text holds `if ...; then` read as unknown.",
  "fix": "Add those cases to ChildCiScopeFlag.",
  "blocks": false
 },
 {
  "gap": "F8 [Nit] other: the strict run on claude-settings prints about 80 new scope-flag unknown lines",
  "file": "lint/compliance_probes.py ci_scope_flags",
  "problem": "`ci` on claude-settings gives 79 `scope-flag: unknown` lines, one per step, because the scope step calls ci-scope.sh. They repeat two refs (code, records_only_skip).",
  "fix": "One line per job and ref, or per ref, with a count.",
  "blocks": false
 }
]

### unknown
[
 "Checks run: `ci` at the head on the six child clones and claude-settings: scope-flag passes on the six; the only new cap hit is banchi checks.yml `timeout -k 5 130 sh -c apt...` (a true hit by hang-stop; banchi's lane must delete it). The other gaps listed are silence-stop, timeout-minutes and hang-shell lines, not from the new command reads. single-case probes of ci_command_caps, ci_written_flag and the two groups in red-run copies; the one failing test (red).",
 "The rest of the builder's ChildCi* run (140 of 141 pass) was not replayed. Exact-output pins in other suites: unknown until CI runs.",
 "How often a called script has a command that does not parse was not measured: the guard refused that red-run call (rule other-checkout). I did not retry it in another spelling. It was a read-only script, so it may be a false alarm of that guard."
]

## Stage 6

### head
69751eddddbf993a63df72aae420f3200df6b7bf

### report
Done: BUILT (tests only) 69751eddddbf993a63df72aae420f3200df6b7bf, pushed to lane/ci-caps-and-scope. Worktree /home/user/claude-settings/.claude/worktrees/wf_02d17ec7-241-6, file lint/test_compliance_probes.py.
- Red on bfe8c15 by assert, 19 subtests: F2 (3), F3 (7 retried caps), F4 (1), F5 (3 wrapper/flag forms + 2 called scripts), F6 (2), F8 (1).
- F1: the control is re-pointed with needed=True and passes. F7: scanner case passes on the head; a mutant (re.match to re.search) turns it red.
- Tags: extended 7 cases; new: skipped-block flag, shell-like text in a scope script, one line per flag.
- Checks: check_red_run rc 0; cheap-lints --diff origin/main 53 of 53 pass.
Deviations: the test edits were already uncommitted in this worktree at my first diff (written 03:33:59 UTC, after its 03:32:53 checkout, apparently an earlier attempt of this step). I reviewed, ran and committed them. Commit co-author is Sonnet 5.6, the model that ran, not the brief's Opus line.
Next: builder makes F2-F6 and F8 green.

### unknown
[]

