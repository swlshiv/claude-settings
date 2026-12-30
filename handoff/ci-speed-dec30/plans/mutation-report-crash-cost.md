# Stage 1: the plan (opus)
**Point.** Build C (TypeScript). Build no early stop for A: the logs show it would delete real kills. B needs no tool change: banchi splits one test file. Read at origin/main b0c6ddb6a. ms = hooks/mutate_shared.py, mg = hooks/mutate_guard.py.

## Premises
1. "A crash is no kill" (code): holds. ms rule 1 above `FAIL_LINE`, `NOT_RED_KINDS` ms:713.
2. "Slower: 36:44 against 26:36" (log): fails in part. 36:44 includes the known-defect step. The report step took 35:39 (22:30:08 to 23:05:47) against 26:36. Still slower, but on another change.
3. "Two suites crashed on edit `mp`" (log): fails as proof. cli_identify is red on clean source (clean run `hi`), so it is unusable. Only emit_pricing is a proven crash. 49 suites were green, not 48.
4. "send_markdown ran 1,787.7 s, last and alone" (log): holds. Alone 22:44:16 to 23:05:43, 21 min 27 s. It started early (22:35:56), so order does not fix it.
5. "It was crashed either way, so stopping loses nothing" (brief): fails in general, see A.
6. "No TypeScript line of banchi was ever scored in CI" (log): holds for both logs, unknown for older runs.
7. "The child's install has the package": holds for banchi (app/package.json) and q_max. Fails for mailaudit, home and ios-adblock: no typescript in any lockfile. Their JavaScript needs the same parser.
8. No time cap (decision hang-stop): holds.
9. mutate_shared.py and mutate_guard.py are test content (item 447 a, decision builders-cannot-edit-tests): holds. Only a test-author edits them.

## A. Early stop after a crash: do not build
Seven banchi runs print per-suite lines: 52179296554, 52179374830, 52181338360, 52181818309, 52182013791, 52182032156, 52182146907. They hold 13 mutants: 10 killed, 1 crashed, 2 survived. The "before" log has no per-suite lines: unknown.

Three mutants had a proven crash. **Two of the three were then killed by another suite:**
- 52181338360, pipeline_routes.py:5344: emit_pricing crashed, price_fresh killed.
- 52181818309, capture_server.py:11686: undo_queues crashed, card_aim killed.

| Candidate | Result on these logs |
|---|---|
| stop at one proven crash | loses 2 of 10 kills; the brief's own run reads 0/2, not 1/2 |
| two proven crashes | never fires, saves 0 s |
| hold back slow or far suites | price_fresh (the killer) and send_markdown (the slow one) share no name word with the file; only run time separates them, which is a time cap |
| stop a crashed mutant's last lone run | saves 21:27 in 1 of 7 runs, loses no kill here; but in a repo with two suites per file it always drops the second. Not built; it needs the owner's word |

A also misses most of the cost. In 145 scored banchi artifacts (a sample, read by REST), 359 mutants ran: 101 killed, 25 crashed, 233 survived. A survivor pays the full list too.

## B. The long tail: banchi's change, no tool change
- In the same run's ordinary CI (jobs 161359397427, 161359397447, 161359397563), the 85 checks of send_markdown.py sum to 780 s. `check_master_take_off_mutants` alone is 286 s. Why the report took 1,788 s: unknown.
- Remedy: banchi moves that check, and about half of the rest, into new `harness/tests/t7/<group>.py` files with a `CHECKS` tuple. Its picker already lists each such file (docstring of scripts/tests-for.py), and the py part's `tests` regex takes it (mg:4561).
- Estimate, not measured: 3,884 suite-seconds in the log over 4 cores, plus 105 s of set-up, is about 18 min against 35:39. It helps survivors and loses nothing.
- `file::family` would need a change to `BANCHI_MODULE_RUNNER` (mg:4459), which ignores GUARD_FAMILY, and to banchi's picker. Do not use it.
- The lead mails these numbers to the banchi session that asked.

## C. TypeScript: cause
- `lazy-typescript.mjs` `load` resolves only from its own path. The action's download has no node_modules.
- `_replay_in` (ms:1675) calls `js_mutants` before `_ensure_deps`, so the child's install does not exist yet.
- No check told us: checks.yml:2521, 2582 and 3251 run `npm ci` before our suites. `changed_main` exits 1 only when no mutant ran in any part (mg:4839). The summary greps three labels, none for a skipped file.

## Acts, in order
**1. Red cases (test-author), one commit.** Practices P2 and P12 of `test-practices`; no merge practice applies.
- hooks/test_mutate_js.py `EngineTests`: a copy of engine and loader with no node_modules, and `MUTATE_TYPESCRIPT_DIR` naming a folder that holds the package: it parses.
- hooks/test_mutate_replay.py, new class `TypescriptHomeTests`. Patch `mutate_shared.JS_ENGINE` to such a copy and drop NODE_PATH.
  - a) The profile's install puts typescript in the child's folder only: status OK, made > 0, killed > 0, install count 1.
  - b) The child has none: a stub `npm` on PATH installs it once for two files.
  - c) No `npm`: each file is skipped with the text below.
- hooks/test_mutate_ci.py `ChangedTests`: a two-part profile, one part unreadable, one scored: exit 0, a `not read:` line, and `not_read` in the JSON. `ReportSummaryTests`: the summary shows that line at exit 0 and exit 1, and the step prints the warning.
- Controls, green today: with its own node_modules present, the tool uses that and installs nothing; a Python-only change starts no npm.
- These files need the root `npm ci`, so the red run is local (decision red-run-trailer-on-test-commits).

**2. Pin for A (test-author).** `ChangedModeSpreadTests`, new case: suites `crash`, `kill`, `slow`; mutant 1 meets all three, mutant 2 only crashes.
- Want: mutant 1 killed, `slow` stopped; mutant 2 crashed after all three suites ran on it.
- Suite runs before and after this lane are equal; the report gives the count.
- Green today, so its Red-run uses `red-run --replace`: in `pair`, `if kind == "assert":` above `state["killed"] = True` becomes `if kind in ("assert", "crash"):`.

**3. hooks/mutate_shared.py (test-author).**
- `_install_once(folder, steps)`: split out of `_ensure_deps` (the DONE and FAILED marks and the step loop). Same behaviour.
- New `_typescript_dir(repo, sha, profile, deps)` returns (folder or None, why), asked once per replay and only when a non-Python file has changed lines. It looks for `node_modules/typescript/lib/typescript.js` in this order:
  1. the tool's root, two folders above `JS_ENGINE`: return None, the loader finds it;
  2. the child's `_ensure_deps` folder, when `link` is node_modules;
  3. a folder under `deps` with claude-settings' own package.json and package-lock.json, filled by `npm ci --ignore-scripts --no-audit --no-fund`.
- `js_mutants(..., typescript=None)` passes the folder as `MUTATE_TYPESCRIPT_DIR`.
- `_replay_in`: no folder puts the reason in `parse_errors`. A refused child install still gives today's install cause at the later `_ensure_deps`.
- `changed_summary` adds `not_read`; `format_changed` prints it last. Sources: each `skipped` file, and each row with a `no_run_cause` and no skipped file.

**4. hooks/mutate_guard.py (test-author).** Docstring of `changed_main` only. Exit codes stay.

**5. Loader (builder).** skills/plain-english-map/scripts/lib/lazy-typescript.mjs `load`: own path first, as today. On MODULE_NOT_FOUND, use `createRequire` from `MUTATE_TYPESCRIPT_DIR` when set. Else today's error, unchanged.

**6. actions/mutation-report/action.yml (builder).** Add `not read` to both greps, one warning, and one description sentence.

**7. Records (record-writer).** Decision mutation-ci-report-and-replay:
- Report bullet: the `not read:` line and the three places the parser comes from.
- The log: the `not_read` key.
- Cost: the A table, B's numbers, C's starts.
- SKILL.md line 104 and debt skill-copy-no-typescript: only the sentence that becomes false.

## Answer texts
- `not read: app/src/Pricing.tsx (no typescript package: npm is not on PATH)`
- `not read: app/src/Pricing.tsx (no typescript package: install exited 1: <last 300 characters>)`
- `not read: app/src/Pricing.tsx (parse error: <first line>)`
- `not read: the ts part (install exited 1: <last 300 characters>)`
- Warning: `::warning title=Mutation report::some changed files were not read, so the catch share leaves them out`
- Record, for A: "A crash stops no other suite. In seven banchi runs of 2026-12-27, two of the three mutants with a proven crash were then killed by another suite."

## Cost
- No long-lived process, timer or log.
- Python-only change: 0 new starts.
- Child with typescript in its install: 0 new kinds of start. The ts part now reaches its own `npm ci` and suites, which the failed read skipped.
- Child without it: one `npm ci` per part that has changed JavaScript lines, shared through `deps`.

## Risks
- **C makes banchi's report longer until B lands.** Parts run in series, and the ts part now runs for real. Its time is unmeasured. For scale, the known-defect step, both installs included, took 64 s. Read the first run after `stable` moves.
- A child on a typescript without `lib/typescript.js` falls to our pinned 5.9.3.
- `typescript-home.test.mjs` says the package never comes from the host. It stays green because our own path is first; its header needs one clause.
- Whether a lint lists allowed env names: unknown.
- mailaudit's, joyous's and q_max's artifacts could not be read: unknown.

## Checks (through `verdict`, at most three at a time)
test_mutate_js.py, test_mutate_replay.py, test_mutate_ci.py, test_mutate_report.py, actions/test_action_metadata.py, .github/scripts/mod-tests.sh, .github/scripts/map-check.sh. Real proof: a scratchpad copy of banchi and of the tool without node_modules, `--changed --limit 2` on a change to app/src: the ts row reads OK with made > 0.

# Stage 2: the refuter (opus): HOLDS WITH CHANGES
## Changes (they win over the plan)
1. Act 5 (loader) goes. In act 3, `js_mutants` starts node with NODE_PATH set to the found `node_modules` folder, put before any NODE_PATH already set. Then no new env name `MUTATE_TYPESCRIPT_DIR` is needed, and the plan's unknown about a lint of env names goes away. SKILL.md line 104 needs no edit. The loader and typescript-home test headers say the package never comes from NODE_PATH; correct those two clauses, since that is already false today. In the act 1 tests, clear the inherited NODE_PATH: this machine sets it, and a bare copy of the loader finds a global typescript 6.0.3 through it.
2. Part B's facts and the mail to banchi must say that send_markdown.py is usually unusable in this report, not only slow. 14 of the planner's 35 banchi logs list it as "not green on the clean source (crash)". Where its full time is shown: 52179296554 crashed after 514.2 s on the mutant and again after 432.3 s on clean source; 52182013791 crashed after 736.9 s and 734.6 s. The green 1,787.7 s run is the odd one. The mail asks banchi to find the clean crash first, then split the file.
3. Delete "loses nothing" and mark the "about 18 min" estimate as resting on one run in which the suite was green. The mail also names cli_identify.py: red on clean source in most logs, and about 365 s of suite time in the brief's own run.
4. The real proof of C must report the wall time of the ts part (install, checkouts and suites), and the report must give that number before the merge. The plan leaves it unmeasured while it says banchi's wait grows, and less waiting is the brief's aim.
5. In `_typescript_dir`, when the child's own install is refused, stop there and use that cause. Do not run the fallback `npm ci`: the later `_ensure_deps` returns the saved refusal anyway, so the fallback is wasted.
6. Correct the Cost lines. The fallback is one `npm ci` per run, not per part, because `deps` is shared and the folder is marked DONE. Also state that a JavaScript change with lines but no mutable site now pays the child's install, which today it does not.
7. The lane's report says plainly that no act here shortens the report: A is not built and B is banchi's work. The before and after suite-run counts are equal by design.
## Why
Read at origin/main b0c6ddb6a (stable is the same commit), the two banchi logs, and the planner's saved logs and artifacts. I made no GitHub calls.

**Premises that hold**
- A crash is no kill: hooks/mutate_shared.py rule 1 and `NOT_RED_KINDS`.
- The A evidence is right. In the seven runs with per-suite lines I count 13 mutants: 10 killed, 1 crashed, 2 survived. Three had a crash proven by a green clean run. Two of those were then killed by another suite: pipeline_routes.py:5344 by price_fresh, and capture_server.py:11686 by card_aim. A stop at the first proven crash would turn the brief's own 1/2 into 0/2. Not building A is right.
- The artifact totals match: 359 mutants ran, 101 killed, 25 crashed, 233 survived.
- The 3,884 suite-seconds match the log.
- The cause of C is right. `load` resolves only from its own location, and `_replay_in` calls `js_mutants` before `_ensure_deps`. `changed_main` exits 1 only when no mutant ran in any part, and the summary grep has no label for a skipped file.
- The lockfile claims hold for banchi, q_max, mailaudit and ios-adblock. home has no lockfile.
- The two mutate files are test content, so a test-author edits them (decision builders-cannot-edit-tests, the rule on what builders may change).

**Premise that fails**
- B treats send_markdown.py as a long but healthy suite. The logs show that it usually crashes on clean source after 7 to 12 minutes. The plan never says so, though the planner had these logs. In run 52179296554 that unusable suite was the last 12 minutes of the report. A split alone may only move the crash. The cause of the crash is unknown.

**Simpler route, tested**
- I ran the unchanged loader and the unchanged `mutate_js.mjs` from a copy with no `node_modules`. With NODE_PATH cleared, the load failed. With NODE_PATH naming another folder, both loaded the package from there. Node looks in its own `node_modules` first, so the order the plan wants is kept. This drops one product file, one env name and one doc edit, and gives up nothing. The repo already uses NODE_PATH this way in checks.yml.
- An unconditional `npm ci` in the action would be simpler still. It would add an install to Python-only changes and would not prove the case the brief asks for, where the package is only in the child's install. I do not recommend it.

**Break the plan lets pass**
- C lands before B, so banchi's report gets longer by an amount nobody has measured. The planned real proof can measure it at no extra cost.

**Not checked**
- The 780 s and 85-check sum from ordinary CI. I confirmed only the 286.18 s check.
- Whether joyous has the package.
