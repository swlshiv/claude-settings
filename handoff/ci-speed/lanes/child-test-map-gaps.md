# Lane child-test-map-gaps: what each finished stage returned

In order: plan, refuter, red tests, build, review, fix tests, fix, fix check, as far as the lane came.

## Stage 1

### plan
POINT: buildable, with one narrowing. "Every tracked non-Markdown path" gives mostly false `no-rule` lines on old data files. Judge every CODE file instead, and print how many paths were not asked. Read at origin/main d52922f15a. The brief's code files are unchanged since a24e8ea778.

PREMISES
- P1 [read] The probe sees only paths of the newest 20 changes: HOLDS. pick_check.py `judge` (659, `wanted` 675), `--count` 20; compliance_probes.py:5017.
- P2 [ruling] Owner, 14:57 CST Dec 26, 2026, in decision strict-run: HOLDS.
- P3 [notes] "Judge every tracked non-Markdown path": FAILS on outcome. ios-adblock, whole tree: 8 `no-rule`, all icons, asset JSON, lists or a licence, 0 code. home: 45, 10 code. degen: about 486, about 400 of them images, text, JSON and plists. banchi holds 5,312 jpg.
- P4 [notes] "degen has about 686 product files": not matched. 2,763 non-Markdown paths; 570 code files that are no test.
- P5 [read] Many paths go in one command only for the shared picker (`takes_many`, hooks/select_words.py), so home and ios-adblock: HOLDS.
- P6 [read] PR 5256 does not clash: HOLDS. It edits ci-scope.sh, mutate_guard.py, their suites and records.
- P7 The three-repos picker branch covers degen: UNKNOWN. The shared-picker plan leaves q_max and banchi to a later plan.
Simpler route: reuse the `no-rule`, `shared`, `missing-test` and `select-failed` kinds. Grading and the exception row then need no new code.

SETTLED
1. Asked: each path HEAD holds that is code by `language_of` (lint/check_comment_narration.py, rows of lint/code_check_standard.json). Left out:
 - a test of the profile (it picks itself);
 - `sql` and `jinja` (text another program loads: 104 frozen q_max migrations, 3 home rollback files);
 - `docs/` (sketches).
 Recent changes are judged as today, data files included.
2. Cost. "Load" = wall time on this 4-core machine at load 15-20.
 | clone | asked | time |
 | ios-adblock | 77 | 4 s |
 | home | 110 | 8 s |
 | mailaudit | 139 | 97 s, 91 CPU s |
 | banchi | 445 | 482 s, 71 CPU s |
 | degen | 570 | ESTIMATE 14-20 min idle (about 6 CPU s per ask) |
 | q_max | 777 | ESTIMATE about 21 min idle (6.4 CPU s per ask) |
 Every path would cost degen about 67 min and q_max about 45. No time cap; CPU use keeps the hang stop quiet.
 Real cut, NOT this lane: a picker that takes many paths. With the parse kept, all 2,763 degen paths took 14 CPU s and all 1,672 q_max paths 10 CPU s. Name this to the compliance session, which owns the `select` rows.
3. Exceptions hold. degen's server/api.py and server/db.py still go in as `--also`, asked once. degen has 8 wide files, so its cut `shared` line stays a miss until the other 6 are split or granted. A row of more than 3 files can never excuse, since the line is cut at 3 (exists today).
4. Deleted: not in HEAD, not asked. Generated: judged if code. Binary: not code. A test: not asked; one that over half the tests import would be missed (0 in degen and q_max). A helper beside the tests is asked. Not UTF-8, empty, or a path with a space: `language_of` reads the suffix, or the first line when there is none.

ACTS
A. Test-author, ONE red commit, lint/test_compliance_probes.py: new class `ChildTestMap(StrictSteps, unittest.TestCase)`. Build children as `TestPick.child` does; run `strict(repo, real=("test-pick",))`. "Old" = one commit, then 20 commits of a narrow file.
 Red (assert the item line, never a crash):
 - old `t/helper.py` picks 4 of 5 tests -> `test-pick: shared: partial - t/helper.py 4/5`; assert first that a plain `test-pick` run does not name it;
 - old code file with no test -> `no-rule: gap`;
 - old file that lists a gone test -> `missing-test: gap`;
 - old file whose select exits 37 -> unknown, never a pass;
 - path with a space; no-suffix script with a python first line;
 - 4 wide old files -> `showing 3 of 4` and the command line below.
 Controls, green before and after: narrow old file; wide old file on the exception row; old `.github/workflows/x.yml` with a zizmor step; old png, `.sql`, `docs/x.py`, empty no-suffix file, non-UTF-8 data file; plain `test-pick` unchanged.
 Practices: test-practices P2, P3, P8, P11, P12. `Case: new: none covers a strict read of unchanged files`.
B. Builder, skills/ci-hygiene/pick_check.py:
 - `NOT_ASKED = ("sql", "jinja")`, with its reason;
 - new `code_files(root, held, every)`: sorted paths by the rule above; turn check_comment_narration's `Unread` into this file's `Unread`;
 - `judge`: with the flag, add these paths to `wanted`, then after the history loop put each unseen one through `path_tests` into `picks`. A failed select goes to `also_failed` (so `skip-any` stays) and to `failed_paths`; move the `also_failed` setup up. `skip-any` reads `history` only, so it does not move;
 - stderr progress each 25 files: `code file 25 of 570`;
 - `LINE_KINDS` gains `every-code-file`;
 - `main`: flag `--every-code-file`; error beside `--replay-only`;
 - docstring: flag, cost, limits.
C. Builder, lint/compliance_probes.py, test-pick part:
 - `PICK_EVERY = []` beside `PICK_ALSO` (5013), added to argv in `probe_test_pick`. `main_strict` sets it to `["--every-code-file"]` where it fills `PICK_ALSO` (6192) and clears it in the `finally`;
 - show `every-code-file` ungraded, like `whole-tree`;
 - under strict, when a graded list has over 3 hits, print the command line below;
 - docstring at 243.
D. Test-author, skills/ci-hygiene/tests/test_test_pick_check.py, new class `EveryCodeFile`, after B: flag output; each path asked once; a plain report equal line for line; `skip-any` equal with and without the flag; the `--replay-only` error. An unknown flag is no red (P3), so prove these by mutants with `bin/red-run`: drop the test exclusion, drop `docs/`, send failures to `failed`.
E. Records (record-writer):
 - docs/debts/child-test-map-gaps.md: What = "A strict run asks about every code file. Not asked: data files, SQL, templates, docs/, and a test that other tests import." Retire = "Class `ChildTestMap` in `lint/test_compliance_probes.py` shows the breach red." Keep `Holes: 37`.
 - docs/decisions/strict-run.md: line 12 area, add: "Under strict it reads every code file, not only recent changes." In the shared-row bullet replace "since a `shared` line names only files that a recent change holds" with "since a `shared` line is cut at three files and names no data file that no recent change holds". Add the cost table and the narrowing as a session pick.
 - ci-hygiene SKILL.md step 22: a row for `every-code-file`, and "A strict run adds `--every-code-file`".
 - compliance-check probes.md, "Test pick": the same sentence.

ANSWER TEXTS
- Report: `every-code-file: <n> asked; not asked: <t> tests, <o> other paths (data, SQL, templates, docs/)`
- Probe: `  every-code-file: <same text> (pick_check.py)`
- Existing: `  no-rule: gap - <3 paths>; showing 3 of <N> (pick_check.py)`; `  shared: partial - <path> n/m, ...; showing 3 of <N> (pick_check.py)`
- Command: `  every hit: python3 ~/.claude/skills/ci-hygiene/pick_check.py --root <root> --every-code-file`
- Usage error: `--replay-only asks about no code file`
- Unread: `ERROR the code languages cannot be read: <reason>` (exit 2, so unknown)

HITS PER CLONE (code files under this rule)
- ios-adblock: 0 wide, 0 no-rule.
- home: 1 wide (web/model.js 32/57), 5 no-rule. All 6 judged real: tools/no-camera-fetch.sh has a test the map misses; duo_fold_path.sh and install-xcodegen.sh run in CI; addon run.sh has no test; fail-line.reporter.mjs is unmapped.
- mailaudit: 1 wide (test/fail-line.mjs 22/25), 6 no-rule. 5 real: worker/orders.mjs (worker/core.mjs loads it), extension/pull.js, dev-server.mjs, check-golden.mjs, the wide helper. 2 weak: gen-icon.py, copy-photos-to-worker.mjs (one-off scripts).
- degen: 8 wide, 73 no-rule (61 under app/, looks like one cause: no link from app files to browser specs). Ten judged: 7 real (gen.py, clean_idle_builds.py, comment_check.py, ts_facts.mjs, tests/run.py, deploy-degen, fetch-blocklists: a test or CI names each), 3 weak (smoke_chan.py, smoke_reddit.py, phone_storage_audit.py).
- banchi: about 145 wide, about 160 no-rule, not split into old and recent. Ten judged: 8 real map gaps (tests-for.py, map-check.py, janitor and worktree-create.sh have selftests; orderView, liveCheck, cardNumber, useSearch are named in browser specs), 2 weak (split-debts.py, audit-history.py). 2 `pick-miss` lines are not from this change.
- q_max: 76 wide, 0 no-rule. By import count only (money.ts 459/601, costObservation.ts 441, vendorNames.ts 369); 4 are wide only through its computed-import rule. Ten not opened one by one.
degen and q_max counts come from my in-process copy of their pickers, not from pick_check. The builder reruns all six for the final report.

RISKS
- Strict on degen and q_max gets about 15-20 min slower until their pickers take many paths.
- Each kind is still one miss, so a long list shows as 1.
- A wide data file that no recent change holds stays unseen; the count line says so.
- `.css` is `not_code` in the standard, so old css is not asked.

AMBIGUITY for the orchestrator: the brief says every non-Markdown path and this plan says code files. To keep the brief's words, drop the `language_of` filter in `code_files`; the cost is the P3 false lines and the longer times.

CHECKS, each through `verdict`: A red on its parent commit; the two suites green after B-D; strict on six fresh clones at origin/main, with time, counts and ten hits each. The home clones lag their own origin/main, which strict reads as unknown.

## Stage 2

### verdict
HOLDS WITH CHANGES

### changes
1. In `code_files`, ask a path when `language_of` names a language OR a profile part's own `code` pattern matches it (REPLAY_PROFILES, hooks/mutate_guard.py). Without this, 55 product `.css` files are never asked: 47 in banchi, 8 in degen. Both profiles name css as product code. Add a red case: an old product `.css` file with no test. Remove the plan's risk line that says old css is not asked.
2. Drop the blanket `docs/` exclusion. Its reason ("sketches") is false: mailaudit's docs/plans/cloud-setup.sh is the live Setup script of its cloud environment. Leave out only the layout's design folder, read through `layout.candidates(root, "design")`, which `needs_no_test` in pick_check.py already uses. Change three things to match: the `docs/x.py` control, the "drop `docs/`" mutant, and the debt, SKILL.md and count-line texts. Outside docs/design this adds two old sketches in home and seven files in banchi. Name them in the report.
3. Write the `language_of` call out in full: `language_of(os.path.join(root, path), std, names)`, where `names` is every row of the standard except NOT_ASKED. The default `names` (SCANNED) drops zsh, jsx, PowerShell and batch: 7 files in ios-adblock and 2 in mailaudit. A path relative to the repo drops scripts with no suffix when the working folder is not the child, such as degen's tools/deploy-degen. Add a zsh or jsx case, and run the no-suffix case from another folder.
4. Show the "asked / not asked" count on a strict PASS too, through `notes` in `main_strict` or an uncounted `note` row. As planned it is an ungraded line, and `judge` in compliance_probes.py drops ungraded lines when the group is `in shape`. So the plan's claim that "the count line says so" is false on the one run where it matters. Add a case for a passing strict run.
5. Name the narrowing in the final report as a departure from the brief, which says every tracked path that is not Markdown. The debt's What line must list all that stays unasked: data files, SQL, templates, Dockerfile and Makefile, the design folder, and tests that other tests import. It must also say that a recent change to such a file is still judged, so its miss disappears once 20 newer changes land. Keep the debt open.
6. Before the filter is final, count the wide data files that it leaves out in home and ios-adblock, where one command takes many paths and the whole tree takes seconds. The plan reports only their `no-rule` lines, never their wide ones. If a real wide file shows up, ask every path of a `takes_many` profile for `shared`.
7. Add the sentences the plan misses, which become false: the docstring of class `Exceptions` ("a `shared` line names only files a recent change holds") and the comment above PICK_ALSO, both in lint/compliance_probes.py.

### why
Read at origin/main 00ca22ba7c. pick_check.py, compliance_probes.py, select_words.py, check_comment_narration.py, code_check_standard.json and strict-run.md have no commit since the plan's d52922f15a.

The design reaches the main breach. An old wide helper gets into `picks`, and the existing `shared` and `no-rule` rules judge it. `skip-any` reads only `history`, so it stays the same. A plain `test-pick` run and `--count` stay the same. The exception row still works, because `--also` reads `picks` first.

**Premises**
- P1, only the newest 20 changes are read: holds (`judge` and `changes` in pick_check.py).
- P2, the owner's ruling of 14:57 CST Dec 26: holds. It is in decision strict-run.
- P3, every path gives mostly false lines: only half shown. The plan counts `no-rule` lines on data files and gives no count of wide data files. The code filter it picks is also too narrow (change 1).
- P5, many paths in one command: holds for home and ios-adblock only (`takes_many`, and the `select` rows of REPLAY_PROFILES).
- "docs/ is sketches": fails. The header of docs/plans/cloud-setup.sh says it runs as root before Claude Code starts, and docs/plans/cloud-sessions.md says the same.
- "The count line says so": fails on a pass. `judge` in compliance_probes.py attaches ungraded lines only to a miss.
- P4, P6, P7, the timings and the hits per clone: unknown. The worktree isolation refused git in the child clones, so I ran no picker there and made no GitHub call. I counted file types by walking the folders, so untracked files may be in those counts.

**False alarms**
- `no-rule` has no exception by file, since only a `test-pick: shared` row names files. The one-off scripts that the plan calls weak (2 in mailaudit, 3 of 10 in degen, 2 of 10 in banchi) stay a miss until each gets a test, a map line or is deleted. That follows the owner's words "each path has a test", so it does not block. The report should say it.

**Simpler route**
- None keeps the outcome today. Asking every path needs no filter, but by the plan's own estimate it costs degen about 67 minutes and q_max about 45. Waiting for the shared picker would make the filter needless, but that plan reaches degen in its sixth lane and leaves q_max and banchi to a later plan. The code filter is a fair stopgap.

**Homes**
- The one new helper, `code_files`, serves one file. The design folder already has a home in lint/layout.py, and the product patterns have one in REPLAY_PROFILES. The plan uses neither.

## Stage 3

### head
941ab8fa9307c6659bc0faca5d32c32718088057

### report
**Done**
- BUILT: red tests, commit 941ab8fa93, pushed to `lane/child-test-map-gaps` (base da5fca3921). Worktree /home/user/claude-settings/.claude/worktrees/wf_6071512c-d5e-3. File lint/test_compliance_probes.py: new class `ChildTestMap`; `Repo.write` takes bytes; `StrictExceptions.degen` takes `recent=`; `StrictSteps` loads line kinds for a real test-pick.
- Checks: ChildTestMap on da5fca3921, 11 of 13 red by assert, 2 controls green. Strict, StrictExceptions, HandRows, TestPick: 70 OK. check_red_run: rc 0. Case: new: none covers a strict read of unchanged files.
- Refuter change 6: home (543 non-code paths) and ios-adblock (69) have 0 wide data files and 0 failed selects, so no extra `shared` ask is needed.
- Contract, pick_check.py: flag `--every-code-file` (error with `--replay-only`). Ask each HEAD path that `language_of(os.path.join(root, path), std, names)` names (`names` = all `std["languages"]` rows but sql and jinja), or that a profile part's `code` matches. Leave out tests and only the `layout.candidates(root, "design")` folder. A failed select stays unknown.
- Contract, compliance_probes.py: strict passes the flag; plain `test-pick` prints no `every-code-file`. A strict PASS shows `every-code-file: 4 asked; not asked: 5 tests, ...`. A cut list shows `showing 3 of 4` and `every hit: python3 ~/.claude/skills/ci-hygiene/pick_check.py --root <root> --every-code-file`. Fix the class `Exceptions` docstring and the PICK_ALSO comment.

**Deviations**
- I restored the test file after saving an empty patch (a refused commit meant `git add` never ran). I rewrote it from the diff printed earlier in this run; the stat matches (121+/4-), and the runs above are on the rewrite. No check for this is built or filed.
- Narrower than the brief (code files, not every non-Markdown path): name this in the final report.

**Next**
- After the build: class `EveryCodeFile` in skills/ci-hygiene/tests/test_test_pick_check.py and its three `red-run` mutants (drop test exclusion, drop design exclusion, send failures to `failed`). Not written.

### unknown
[
 "cheap-lints --diff origin/main: 12 of 53 checks passed, the rest reported unknown (ci-job printed no line); none reported fail",
 "The whole of lint/test_compliance_probes.py was not run (over one minute); Repo.write changed, so CI must prove the other classes",
 "No mutant row added under hooks/mutants/: the product lines do not exist yet"
]

