# Plan H. The mutation report for banchi starts twelve suites wrongly. (Read at origin/main 69a0eabe00, and the banchi checkout on this machine.)

**The refuter's changes win over the plan where they differ.**

## protects

PREMISES
- Holds: the PATH lacks the tool's own Python. `run_suite_file` in hooks/mutate_shared.py (line 907) passes the caller's PATH on, and banchi's `./banchi` picks `.venv/bin/python`, else `command -v python3`. The checkout has no `.venv`.
- Holds: `BANCHI_HARNESS` is not set. No file under hooks/ or actions/ names it. banchi's Makefile sets it in `harness` and `harness-part`.
- Holds: `demo-assets` is left out (`sparse_skip`, hooks/mutate_guard.py line 4469).
- Fails: the note's cost of 'about 276 MB' for each copy. On this machine `demo-assets/mirror` is 281 MB of 287 MB. The parts that the failing suites name (`cards.json`, `photos`, `extra`) are under 7 MB.
- Fails: the note's 'main risk', a 60-minute job cap. banchi's checks.yml here holds no `timeout-minutes`.
- Fails: the note's companion fix, to pass `--budget` in the action. The owner removed it: "b) Remove them", 11:04 CST Dec 14, 2026 (decision `mutation-ci-report-and-replay`). This plan does not bring it back.
- Fails: the note's line numbers. On main the runner starts at line 4367 and the py part's skip is line 4469.

WHAT IT PROTECTS (decision `mutation-report-scores-suites`)
This is a report, not a refusing rule. It answers whether the tests catch anything. A suite that is red on the clean source is unusable, so it cannot vouch for a line. The harm now, from the note: '0 of 10 planted edits caught' in runs 51338905515 and 51343518283, which reads as bad tests when the tool started them wrongly.
- Owner, 11:51 CST Nov 23, option a (paraphrase): a timeout gets its own verdict and is never a kill.
- Owner, 2026-11-10 16:47 CST (paraphrase): exit 1 when no mutant ran, since 0/0 would read as a pass.
- Owner, 2026-11-08 17:19 CST, item 447 a (paraphrase): hooks/mutate_guard.py and hooks/mutate_shared.py are test content, which only a test-author edits.

## cause

Three separate faults, all in the banchi py part.
1. `BANCHI_MODULE_RUNNER` (hooks/mutate_guard.py line 4367) runs in the tool's venv, but the commands a suite starts look up `python3` on PATH and get one without the packages. Seven suites: cli_identify, emit_pricing, one_list_wire, pipeline_fetch, price_fresh, pricing_ticks, send_markdown.
2. `"sparse_skip": ["demo-assets", "vendor"]` (line 4469) removes files that t6_geometry (line 538 reads `demo-assets/extra/photos/0000.jpg`), store_core and undo_built_on read. `_make_checkout` in hooks/mutate_shared.py (line 1353) compares only the first folder of each path, so a profile cannot skip `demo-assets/mirror` alone.
3. The runner copies `harness/run.py`, but not the variable the Makefile sets with it. auto_setup asserts that variable.
Whole T7 (t7_store_and_seams) has all three.

## change

Fix the shared start, not the suites. banchi itself changes nothing.

ACTS, IN ORDER. A test-author makes acts 1 to 3, because both files are mutation tests (item 447 a). A builder would be refused.
1. Write the red cases below. Practices P2, P3, P8 and P12 of `test-practices`. Proof: a red run on 69a0eabe00.
2. In `BANCHI_MODULE_RUNNER`, before the first harness import, set `os.environ["BANCHI_HARNESS"] = "1"` and put `os.path.dirname(sys.executable)` first in PATH. One place serves both callers: the report, and `actions/touched-tests`, which runs the same argv. Do not resolve `sys.executable` through its symlink, because that leaves the venv.
3. Let a `sparse_skip` entry name a path below the top: skip a file when its path equals the entry or starts with the entry plus `/`. Top-level entries behave as before. Then set the py part to `["demo-assets/mirror", "vendor"]`. Leave the ts and self-test parts as they are. Each copy then grows by about 7 MB, not 287 MB.
   Fallback: if a suite proves to need `mirror`, use `["vendor"]` for the py part, as the note says.
4. Correct the comment above the runner (T6 'needs demo-assets', so 'reads unusable') and the profile-key comment in mutate_shared.py. A record-writer corrects the same sentence, and line 70, in `mutation-report-scores-suites`, and deletes the old note `banchi-cli-identify-red-clean` in docs/debts/notes.md, whose cause is now known.
5. Prove it on the real repo before ready: run the tool with the lane's code on a banchi clone, `--changed`, `--limit 2`, on a change that selects several of the twelve suites. Proof: the twelve no longer read unusable, and at least one mutant is killed by an assert (P3: a crash is no kill). Record the wall time.
6. If act 5 shows a long run, do not add a time limit. Take the slow suite (send_markdown, 2410 s on a loaded Mac) out of the list that banchi's `scripts/tests-for.py` prints. The record allows a picker that leaves slow suites out on purpose. That is a separate change in banchi.
7. Merge under `merge-practices` M3. banchi reads the action at `@stable`, so the fix reaches it only when `stable` moves.

RISKS
- The report gets slower, because suites that crashed early now run whole, once clean and again for each surviving mutant. banchi's all-jobs-passed job waits for it. It took 13 and 20 minutes with ten edits per part.
- Suites that are green today run with a new PATH and variable. Act 5 must include some of them.

## red cases

- A fixture module whose `run()` starts `python3` and imports a package that only the tool's venv holds: red today, green after. The suite must read the interpreter it reached, not the PATH text (P1).
- A fixture module that passes only when `BANCHI_HARNESS` is `1`, read at import time and in a child process: red today, green after.
- The same two modules when the caller already exports `BANCHI_HARNESS=0` and a PATH with another python3 first.
- `sparse_skip` with `demo-assets/mirror`: the checkout holds `demo-assets/cards.json` and no file under `demo-assets/mirror`. Red today: the entry skips nothing.
- Control: `demo-assets/mirror` does not skip `demo-assets/mirror-notes.txt`, and a top-level entry such as `docs` still skips the whole folder (the case at line 1932 of hooks/test_mutate_replay.py stays green).
- The banchi py part, read from the real profile, keeps `demo-assets/extra/photos/0000.jpg` and `demo-assets/cards.json`. The ts part still leaves out all of `demo-assets`.
- A failing module still prints `FAIL:` and exits 1, and a raising module is still a crash (the existing `BanchiRunnerTests` stay green).
- A path with a space in the install folder.

## bypass

No act is refused here, so the reviewer's first try is a false green. (1) A suite reads usable because it skips itself: the runner prints each `SKIPPED` line, so act 5 lists them. emit_pricing's send matrix check still skips, because the copy has no app/node_modules. (2) A kill that comes from the environment and not from the planted edit: the clean control run must be green under the same start, and the kill must be an assert. (3) The PATH line picks the machine's own Python when the venv path is resolved through its symlink: the first red case catches it.

## files

- hooks/mutate_guard.py (`BANCHI_MODULE_RUNNER`, the banchi py part, the comment above them; test-author only; item D also adds a row here)
- hooks/mutate_shared.py (`_make_checkout` and the profile comment; test-author only)
- hooks/test_mutate_replay.py (test-author)
- docs/decisions/mutation-report-scores-suites.md (record-writer)
- docs/debts/notes.md (a delete only)
- No overlap with the other session's four files (guard_core.py, guard_frozen.py, guard_readonly.py, guard_paths.py).

# Refuter: holds with changes

- Read at origin/main 69a0eabe00. banchi was read at local main 7b8620b47 (2026-12-24).
- HOLDS, the three causes: `BANCHI_MODULE_RUNNER` (hooks/mutate_guard.py line 4367) sets neither PATH nor `BANCHI_HARNESS`. The py part skips `demo-assets` (line 4469). banchi's Makefile sets `BANCHI_HARNESS=1` in both harness recipes.
- HOLDS: only a test-author may edit hooks/mutate_guard.py and hooks/mutate_shared.py. The owner removed the action's budget ("b) Remove them"), and the plan does not bring it back. No owner question is needed.
- ANSWERED, the plan's unknown about `mirror`: banchi records that the harness never reads it. scripts/guard-scope.py holds `HARNESS_UNREAD = {"demo-assets": ("mirror",)}`. So `["demo-assets/mirror", "vendor"]` should be safe. No suite was run to prove it.
- ANSWERED, the plan's unknown about slow suites: yes, they are listed for common changes. I ran banchi's `scripts/tests-for.py` on server/send_routes.py, cli/cmd_identify.py, pipeline/join.py and one geometry file. All four lists hold `t7_store_and_seams.py`, `t7/send_markdown.py` and every other T7 group.
- So act 6 is not an 'if'. After the fix, each report runs every T7 check twice: once in its group and once in whole T7. It does so on the clean source and again for each surviving edit. There is no time cap. The note measured send_markdown alone at 2410 s on a loaded Mac.
- CHANGE NEEDED, order: the banchi selector change must land before the claude-settings fix reaches `stable`, because banchi reads the action at `@stable`. The plan puts it last and only if act 5 looks slow.
- CHANGE NEEDED, content: act 6 removes only send_markdown. The larger waste is `t7_store_and_seams.py`. It defines no `check_` function of its own, and its `CHECK_ORDER` is built from the groups' `CHECKS`. Drop it from the list when the groups are listed. First confirm that every group in `CHECK_ORDER` is listed. `scripts/tests-for-selftest.py` may pin the present list.
- PARTLY FAILS, the risk 'all-jobs-passed waits for it': this is true only while banchi's main has no merge queue. With a queue, checks.yml sets `pr_full` false on drafts and ready runs, so the report job skips. The queue run then replays only the known defects. In that case the fix helps manual runs only. Whether the queue is on is unknown to me. The plan must check it before it claims the gain or the wait.
- HOLDS, the caller claim: the known-defect replay uses each defect's own command, not this runner, so the new PATH and variable cannot turn it red. The local lane lint (`run_shared_touched` in merge/merge_lane_lint.py) is a third caller that the plan does not name. It runs the same command on the owner's Mac, so act 5 should include one run through it or say it is untested.
- FAILS, deleting the old note `banchi-cli-identify-red-clean` as 'cause now known': that note records an assert failure in five older pull requests. The new note shows a crash (TypeError at check 23). No one showed that they are the same fault. Keep the note, or replay one of those pull requests first.
- FIX, line 70 of `mutation-report-scores-suites`: it is a dated result of the 2026-11-02 run and it stays true. Correct only the present-tense sentence about T6 in the ruling section.
- Bypass tried: a green that comes from a wrong start. None found beyond those the plan names. The clean control run uses the same start as the planted run.

## simpler route

Change only hooks/mutate_guard.py: the two lines in the runner, and `sparse_skip: ["vendor"]` for the py part, as the note says. This leaves `_make_checkout` in hooks/mutate_shared.py alone and drops the nested-path rule and its two red cases. The full copy is already normal: the known-defect replay checks out the whole tree with nothing skipped (`_make_checkout(repo, sha, dest, set(), ...)` in hooks/mutate_shared.py), `demo-assets` included. It gives up about 281 MB of temporary disk for each parallel copy, and at most one copy per processor by default. The time to write them is unmeasured. Keep the nested skip only if act 5 shows that the copy time or the disk matters.
