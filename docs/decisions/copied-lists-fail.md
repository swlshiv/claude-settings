# A copied list fails the check

## The ruling

Dec 12, 2026, 14:12 CST: the owner bans a retyped list. Each place points at the home, and the check finds a copy when it is added.

Dec 12, 2026, 15:39 CST: a pointer that cannot work is a named exception, with a check that keeps it equal to its home. The rule covers every shared home, not only lists. An exception with no such check is refused.

Rule `building-one-home-per-capability` says each shared thing has one home, and every other place points at it. For lists, a change that adds or edits a list whose strings another file already holds fails. The check is `lint/check_copied_lists.py`.

- A list is a Python list, set, tuple or dict (its string keys), a JSON array, or the step names or run commands of a workflow in `.github/workflows/`. A step with no name counts as `uses: <ref>`, the form `lint/test_checks_step_scope.py` `identity` gives it, and each line of a multi-line `run:` body is a run command, as `LINUX_SUITES` in `lint/test_windows_split.py` spells them (`workflow_lists`). The run-body change left the `--all` count at 341 on this tree (Dec 12, 2026).
- It is a copy when another file holds a list with at least 80 percent of its strings (`lint/check_copied_lists.py` `SHARE`), and both lists hold 6 strings or more (`FLOOR`).
- The home, between two non-test lists or two test lists that hold each other, is the older file by `git log` (`judge`, `rank_key`). A list that holds another and is not held by it is the home of the smaller. Between a test and a product list, the product list is the home, with one exception under `--base`: a test is the home of a new product list (one its base file held no list of) when the range leaves the test file alone. So a new product list that an older test holds is a copy, and a test that pins an older product list is the copy, never the product list. Under `--all` no list is new, so a test is the home only of a product list it holds and is not held by. Where the home is a test, the line says to move the list to a non-test file and import it in both, so no line tells a reader to import from a test.
- `--base REF` judges the lists the range adds or changes. `--all` lists every copy on the tree and ends with `copied-lists: total <n>`.
- The fix is to import the home or read it at run time. A copy that must stay carries a marker on the line above the list's opener: `# copy-of: <home-path>: <reason>`. `stated_copy` refuses a marker with no reason, and a marker when no list of its home holds every string of the copy. A marker that names its own file is refused. A marked copy is equal to its home or a subset of it, so one string the home lacks is drift. The marker's check is this one. `--base` reads a marker when the range touches the marked list, and also when it touches the named home, because a copy drifts when its home changes (`marked_copies`: one `git grep` for `copy-of:`, no parse). `--all` reads every marker. A marked copy is never the home of the file it names. A workflow takes no comment, so a copy there is fixed by reading the home. A JSON list that must stay has a row in `JSON_KEPT`, keyed `<file>#<json path>`, that names the test (`<file>::<case>`) that keeps it equal to its home. `kept_rows` refuses a row whose JSON file is gone or whose case is gone, and reads the case by its exact name (`name`, `Class.name`, `Outer.Inner.name`), so an excuse does not outlive its test (the coordinator's pick, Dec 12, 2026, under the 15:39 CST ruling above). First row: `.github/stamp.json#merge.readyChecks`, kept by `ReadyListMatchesCi.test_each_ready_check_names_a_step_of_its_job` in `lint/test_checks_step_scope.py`.
- Exit 2 is unknown, never a pass: a base the clone lacks, or a changed file that is not UTF-8 text or does not parse.

## The mistake and the harm

The mistake: a session retypes a list that another file holds. No check read for it, so each copy passed review. A probe on Dec 12, 2026 found 114 of 637 assigned lists of 6 strings or more that another file mostly held (635 when run again on this tree). The check reads every list display, tests included, and finds 342 copies in 1437 lists. Examples: `MAIN_STEPS` in `lint/test_checks_step_scope.py` holds 208 of the 210 step names of `.github/workflows/checks.yml`, and `LINUX_SUITES` in `lint/test_windows_split.py` holds 121 of its 132 run commands.

The harm: the home and its copy drift. A step is renamed in one place, and the other keeps the old name, so a check that reads the copy tests a thing that no longer exists.

## The numbers

Two fixed numbers, each with its reason in the comment above it in `lint/check_copied_lists.py` (`SHARE`, `FLOOR`). Measured on this tree, Dec 12, 2026, with `--all` (330 copies then, 342 since a product list that a test holds counts); a step's lists were read by hand from a random sample.

- Share, 80 percent. 75 adds 18 copies, 2 of 10 sampled real, the rest vocabulary two lists share by chance, such as environment variable names. 85 drops 49, 6 of 10 sampled real: a copy that drifted by one string, such as a 5 of 6 list of merge options.
- Smallest list, 6 strings. 5 adds 367 copies, 3 of 12 sampled real, the rest payload field names that unrelated tests each spell. 7 drops 142, 7 of 12 sampled real, such as the commit value flags that two guard files each spell.
- No cut on a string's length: a cut at 3 characters hides 99 copies, and 5 of the 6 read are real, such as the `.md`, `.txt` extension set that two files each spell. No path is skipped: docs, mods, fixtures and lock files change none of the 330.

## Values

The owner ruled at 15:49 CST, Dec 12, 2026, that a single value typed in two places is judged too, and that it is judged whenever a change touches its line, so that a copy starts failing and gets fixed as things touch it.

The rule. `lint/check_copied_lists.py` also reads module constants: `NAME = <literal>` at the top of a non-test Python file, the literal a non-empty string, an int or a float (`python_constants`). Each name of a chain (`A = B = "x"`) counts. A name counts by its last binding at module level, as the module holds it at run time: bound again to another literal it reads that one, and bound last to a call or by `+=` it is no constant. `--base` judges a constant when the range adds or edits one of its lines (moved lines excepted; the line above counts only when it is the constant's own marker comment, so a line added above a moved constant does not judge it). A range that deletes the marker above a list or a constant edits it too, and judges it, for lists and for values (`freed_openers`: one more `git diff`, limited to files with a changed `copy-of:` line). Only a marker that is the last line its hunk deletes counts, so a marker that leaves with its list or constant judges nothing. It is refused when another non-test file holds the same value in one of two ways (`same_thing`): under the same name, when the name has 2 words, or 3 for a number (`MIN_WORDS`, `MIN_NUMBER_WORDS`); or under any name, when the value is a string of 12 characters or more (`LONG`). The home is picked as for lists (`place_rank`). The line is `<path>:<line>: copied-values: NAME = value is also held by <home>:<line>[ as NAME]. Fix: import or read the home.` `--all` lists every one, then `copied-values: total <n>`, and `copied-lists: total <n>` stays the last line.

The named exception is the list marker, `# copy-of: <home-path>: <reason>` on the line above the constant. It passes only while the named file holds a constant of the same type and value, so it is judged when either side changes (`marked_copies` finds it by its named home). A marker with no reason, and a marker that names its own file, are refused (`stated_value`).

Two departures from the list rule, each on purpose:

- A value is judged whenever its line is touched, though the base held the same pair. A list skips a copy whose strings the base already held (`unchanged`). A value does not, because the owner asked that a copy start failing as things touch it.
- A test file is neither judged nor a home, and a `_test_*` helper is a test file for lists and for values (`is_test`). The shared reader of a test path, `is_test_rel` in `hooks/guard_paths.py`, leaves a helper out, and widening it would change which files a builder may not edit, so this check adds the prefix. `REPLAY_PROFILES` in `hooks/mutate_guard.py` and `lint/check_python_floor.py` both skip a helper too. A test that retypes a product constant keeps it in line by going red when the home changes: of 12 read from the 45 same-name hits, 10 use the constant as a fixture input or an expected value, so a changed home fails them (read, not run). Two stay silent, `LANE_ROLE` in `merge/test_merge.py`, which no case uses, and `RECORDS_PAGE` in `lint/test_retired_names.py`, a path an exclusion skips. A list is different: a test that mirrors a whole workflow list passes while both are stale.

### Measure

Read on `origin/main` at 7fb12714f9, Dec 12, 2026: 5,878 module constants in 615 Python files, 1,528 of them in non-test files. The first count in the brief read 5,680, and its script is gone, so the gap is unmeasured. The three numbers were swept on this tree and each has its reason in the comment above it in the check.

- Same name and value in two or more non-test files: 15 groups, all read. 9 are real: `BATCH_PREFIX`, `DEFAULT_RECORD_BRANCH` (3 files), `GUARD_SUITE`, `PROCESS_ONLY`, `QUEUE_DEFERRED_JOB`, `READY_PAGE_CLEANUP_SECONDS`, `RECORDS_PAGE`, `STANDING_ROLE`, `STEP_DIR`. 6 are chance: `ABSENT`, `UNREADABLE`, `PAGE`, `GIT_TIMEOUT` (twice), `TOOL_TIMEOUT`. The name filter keeps 9 and drops the 6. It was fit on these 15. The replay below is its second check, and no number hit fell in it, so the number rule has no check beyond the 15.
- A string under any name: the cut of 12 characters adds 18 groups to the same-name ones. The band 12 to 19 holds 10, all read: 7 real, 3 low value (a strftime format, a model id, and Claude Code's own `CLAUDE_CONFIG_DIR`). At 10 or 11, 10 more, half chance (`origin/main` under 4 names). Same name alone is not enough: of 21 strings of 12 characters or more that two non-test files hold, 16 carry different names, such as the two spellings of the `mcp__github__update_pull_request` tool name.
- On this tree, 28 lines: 10 by the same name, 18 under another. 25 are real copies, 3 low value, 0 a chance word. 3 of the 28 name `lint/_test_ruling_kind_fixture.py` as the home of the workflow path, and a fixture is no home: the first build read `_test_*.py` helpers as product, and the second reads them as tests. The home it names is the older file, which is not always the one the repo reads as home (`lint/layout.py` for `DEFAULT_RECORD_BRANCH`); the marker names the right one.
- Tests: 69 product constants are typed again under the same name in a test (75 sites), 45 after the name filter. Under any name, 127 test strings of 12 characters or more retype a product string; the first 40 of the 86 of 20 or more were read and are assertions of the product's text or tool names, pins on purpose.
- Name drift, the same name with different values in non-test files: 23 of 1,480 names. 16 read: 13 are a generic name for two unrelated things (`RULE`, `PAGE`, `TIMEOUT`, `CONFIG`, `MAX`, `NAME`), 1 is one thing spelled two ways (`ARCHIVE_REF_PREFIX`, `archive/` against `refs/heads/archive/`), 2 may be (`TIMED_OUT`, `UNREAD`). The check prints nothing on drift and refuses nothing: the brief asked to count and read it, and 1 of 16 is not worth a refusal.
- Replay: see the Replay section, which holds the lists and the values over one run.

### Not seen

- JavaScript: 203 `const NAME = <literal>` lines read by a line match (not built), 12 same-pair groups, none between two product files. Shell: 173 assignments, 11 groups, 5 between product files, all in the install scripts (`install.sh`, `cloud-setup.sh`, `merge/install_from_main.sh`), which run before the repo is there, so they cannot import each other and would need markers. Shell has no parser here and a line match reads a heredoc as code, so it is left out.
- A tuple target (`BATCH_BEGIN, BATCH_END = ...`), a constant below module level, a negative number, a bool, None and bytes.
- A constant built from another (`A = B + "x"`), and a lower-case module name.
- The value that changes in the home while its copy stays untouched and has no marker: the copy no longer equals it, so nothing judges the pair.
- `roadmap/data/steps` against `roadmap/data/steps/`: an exact match misses a trailing slash.
- A same-name hit on a one-word name (`ABSENT`), or on a number with a two-word name (`GIT_TIMEOUT`), is not judged, though a real copy could hide there.

## Cost

CI runs it on pull requests (Dec 12, 2026). Step `Copied lists check` of job `checks` in `.github/workflows/checks.yml` runs `python3 lint/check_copied_lists.py --base "origin/$BASE_REF"`, under the `lint_comment_narration` scope flag that the comment narration check uses (a change with a non-.md path). Step `Copied lists fixture suite` runs `lint/test_check_copied_lists.py`. The check is in `merge.readyChecks` (`.github/stamp.json`), so the ready pass runs it too: it takes under 10 s on a usual change (median 1.2 s), and the longest of the 100 runs below, 15.7 s, was a range that adds a 500-line module. It is not in `merge.readyDiffChecks`, so `bin/cheap-lints --diff` does not run it. A push, a merge queue run and a `.md`-only pull request skip the step.

Reads on demand, inside the one process of the check. No hook, no log, no timer, no process left running. One run for each of the last 100 first-parent merges of main, on a busy machine, Dec 12, 2026: median 1.2 s, mean 1.9 s, longest 15.7 s. The change of that day (a test is the home of a new product list) made no difference: 1.23, 2.04 and 18.8 s before it. The docstring of the check holds the full line and the reader that keeps a run short. Values add a parse of each changed non-test Python file and of the files that spell a judged name, and start nothing more.

## Replay

On the last 100 first-parent merges of main (Dec 12, 2026, `origin/main` 6a8dbd2fa3, one run of the check for each merge, at that merge's tree), the check passes 88 and refuses 12, 17 lines in all: 15 of lists and 2 of values. A test is the home of a new product list, as the list rule says. By line:

- Real, 7: a test repeats a list of a module or the workflow, which is the mistake this record names.
- `.github/stamp.json` `merge.readyChecks`, 5 lines: the `JSON_KEPT` row names a case that is not on main yet, so each merge that touches the file is refused until it lands. The list itself is not a copy.
- `hooks/test_precompact_handoff.py`, 6 of 6 keys of a hook payload dict, held by `hooks/test_checks_never_raise.py`. The keys are the hook fields Claude Code defines. It takes a `copy-of` marker with that reason.
- `hooks/test_precompact_handoff.py`, 5 of 6 words of a `git rev-parse` call, held by `merge/test_merge.py`. The words are git's own. It takes no marker, because no list in the home holds all six words, so it is a known hit: a change that edits that list is refused until the call shares fewer than 80 percent of its words with every other list, or is built by one helper in a non-test file.
- `lint/search_claims.py`, 6 of 6 words of a `git grep` call, held by `lint/test_retired_names.py`. The words are git's own. It is the one line the change added, a known hit of the same kind. A new product list held by a test is the case the change opens, and it found no real one among the 100 merges.

- Values, 2 lines, both real: `QUEUE_DEFERRED_JOB` in `lint/all_jobs_passed_rules.py`, held by the merge tool's script (the only line of its merge, so the one merge that only the values refuse), and `ROADMAP_STEPS` in `lint/search_claims.py`, held by `lint/check_artifact_cites.py` as `STEP_FOLDER`. The earlier window of the values replay also refused `LOCAL_ENV` in `hooks/lease.py`; that merge has since left the last 100.

No rule covers the git-call hits without hiding real copies. Of the 10 lists on this tree that start with `git` (read by hand, Dec 12, 2026), 4 are a test helper retyped in other test files, which is real. The other 6 are git's own words that two files each spell, and a rule that skips a git call would hide the 4. A name from outside this repo has no mark in the list.

## Limits

- A `JSON_KEPT` row is read with `--base` only when the range touches its JSON file or its test file. Its first row names `ReadyListMatchesCi`, which main holds once the ready-list parity pull request has merged, so before then a range that touches `.github/stamp.json` or that test file is refused.
- A change that edits the older test too excuses a new product list that the test holds. A test is the home of a new product list only when the range leaves the test file alone, so a range that edits both is judged as before: the product list is the home. A session can retype a product list into a test it also edits (finding F11 of the fix check).
- A list moved to a new file under a new name reads as new: the base file held no list of it, so nothing marks it a move (finding F12 of the fix check).
- A single value typed twice is read as the Values section says, not a list of fewer than 6 strings.
- Python, JSON and the workflow are read. JavaScript, shell and Swift lists are not.
- A file that git moved reads as new, so it ranks as the newest.
- Not read: two lists in one file, a string joined by `+`, a list built by `+`, `*` or a spread (only its literal strings count), the values of a dict (its keys count), and two files whose `copy-of` markers name each other (each is a stated copy of the other, so no list is the home).
- A git call whose words are git's own is a known hit (see Replay).

Kind: process
Home: lint/check_copied_lists.py
