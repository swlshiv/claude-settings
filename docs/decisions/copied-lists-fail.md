# A copied list fails the check

## The ruling

The owner typed these words at 14:12 CST, Dec 12, 2026, and they are quoted byte for byte:

```text
"I always ban duplication i. insist pointering at all times how did this pass/exist in the first place with no detection"
```

The owner ruled on exceptions at 15:39 CST, Dec 12, 2026, quoted byte for byte:

```text
"I understand sometimes a pointer doesn't work, but those need to be named exceptions with a test/check that keeps them tightly in line, make sense?"
"(this conceptual should obviously apply to anything htat has shared homes vs pointers though i guess)"
```

The rule for every shared home, not only lists: the home is read, not copied. Where no pointer can work, the copy is a named exception that says why and names the check that keeps it equal to its home. An exception without such a check is refused.

Rule `building-one-home-per-capability` says each shared thing has one home, and every other place points at it. For lists, a change that adds or edits a list whose strings another file already holds fails. The check is `lint/check_copied_lists.py`.

- A list is a Python list, set, tuple or dict (its string keys), a JSON array, or the step names or run commands of a workflow in `.github/workflows/`.
- It is a copy when another file holds a list with at least 80 percent of its strings (`lint/check_copied_lists.py` `SHARE`), and both lists hold 6 strings or more (`FLOOR`).
- The home is the non-test list, else the older file by `git log` (`judge`). A test is never the home of a non-test list. When two test files hold each other, the test is the home, and the line says to move the list to a non-test file and import it in both: 173 of the 330 lines on this tree, so no line tells a reader to import from a test.
- `--base REF` judges the lists the range adds or changes. `--all` lists every copy on the tree and ends with `copied-lists: total <n>`.
- The fix is to import the home or read it at run time. A copy that must stay carries a marker on the line above the list's opener: `# copy-of: <home-path>: <reason>`. `stated_copy` refuses a marker with no reason, and a marker when no list of its home holds every string of the copy. A marker that names its own file is refused. A marked copy is equal to its home or a subset of it, so one string the home lacks is drift. The marker's check is this one. `--base` reads a marker when the range touches the marked list, and also when it touches the named home, because a copy drifts when its home changes (`marked_copies`: one `git grep` for `copy-of:`, no parse). `--all` reads every marker. A marked copy is never the home of the file it names. A workflow takes no comment, so a copy there is fixed by reading the home. A JSON list that must stay has a row in `JSON_KEPT`, keyed `<file>#<json path>`, that names the test (`<file>::<case>`) that keeps it equal to its home. `kept_rows` refuses a row whose case is gone, also when its JSON file is gone, and reads the case by its exact name (`name`, `Class.name`, `Outer.Inner.name`), so an excuse does not outlive its test (the coordinator's pick, Dec 12, 2026, under the owner's 15:39 CST ruling above). First row: `.github/stamp.json#merge.readyChecks`, kept by `ReadyListMatchesCi.test_each_ready_check_names_a_step_of_its_job` in `lint/test_checks_step_scope.py`.
- Exit 2 is unknown, never a pass: a base the clone lacks, or a changed file that is not UTF-8 text or does not parse.

## The mistake and the harm

The mistake: a session retypes a list that another file holds. No check read for it, so each copy passed review. A probe on Dec 12, 2026 found 114 of 637 assigned lists of 6 strings or more that another file mostly held (635 when run again on this tree). The check reads every list display, tests included, and finds 330 copies in 1437 lists. Examples: `MAIN_STEPS` in `lint/test_checks_step_scope.py` holds 208 of the 210 step names of `.github/workflows/checks.yml`, and `LINUX_SUITES` in `lint/test_windows_split.py` holds 121 of its 132 run commands.

The harm: the home and its copy drift. A step is renamed in one place, and the other keeps the old name, so a check that reads the copy tests a thing that no longer exists.

## The numbers

Two fixed numbers, each with its reason in the comment above it in `lint/check_copied_lists.py` (`SHARE`, `FLOOR`). Measured on this tree, Dec 12, 2026, with `--all`; a step's lists were read by hand from a random sample.

- Share, 80 percent. 75 adds 18 copies, 2 of 10 sampled real, the rest vocabulary two lists share by chance, such as environment variable names. 85 drops 49, 6 of 10 sampled real: a copy that drifted by one string, such as a 5 of 6 list of merge options.
- Smallest list, 6 strings. 5 adds 367 copies, 3 of 12 sampled real, the rest payload field names that unrelated tests each spell. 7 drops 142, 7 of 12 sampled real, such as the commit value flags that two guard files each spell.
- No cut on a string's length: a cut at 3 characters hides 99 copies, and 5 of the 6 read are real, such as the `.md`, `.txt` extension set that two files each spell. No path is skipped: docs, mods, fixtures and lock files change none of the 330.

## Cost

Reads on demand, inside the one process of the check. No hook, no log, no timer, no process left running. One run for each of the last 100 first-parent merges of main: median 0.85 s, mean 1.25 s, longest 8.0 s. Judging the markers of a touched home added 18 ms a run on average over 10 of those merges (6.79 s without, 6.98 s with, for 10 runs). The docstring of the check holds the full line and the reader that keeps a run short.

## Replay

On the last 100 first-parent merges of main (Dec 12, 2026), the check passes 91 and refuses 9. In 7 of the 9, a test repeats a list of a module or the workflow, which is the mistake this record names. One of the 7 also holds a false alarm, and the other 2 refuse on a false alarm alone. The three false alarms, and what each takes now:

- `.github/stamp.json` `merge.readyChecks`, 17 of 20 names held by the workflow. It takes the `JSON_KEPT` row.
- `hooks/test_precompact_handoff.py`, 6 of 6 keys of a hook payload dict, held by `hooks/test_checks_never_raise.py`. The keys are the hook fields Claude Code defines. It takes a `copy-of` marker with that reason.
- `hooks/test_precompact_handoff.py`, 5 of 6 words of a `git rev-parse` call, held by `merge/test_merge.py`. The words are git's own. It takes a `copy-of` marker with that reason.

No cheap signal tells the last two apart from a real copy. A name from outside this repo has no mark in the list. A command line is the first argument of a `subprocess` call, but a test that spells the command of the code it tests, such as the `lsof` call of `hooks/test_guard_beat.py` against `janitor/sweep.py`, is a real copy, so skipping command lines would hide it.

## Limits

- Not built yet: the CI steps that run the check. They wait for the pull request that changes the workflow.
- A `JSON_KEPT` row is read with `--base` only when the range touches its JSON file or its test file. Until the test of the first row is on main, a range that touches `.github/stamp.json` or that test file is refused.
- A single value typed twice, such as a number or a name, is not seen: the check reads lists of 6 strings or more. The model table has its own check for that.
- Python, JSON and the workflow are read. JavaScript, shell and Swift lists are not.
- A file that git moved reads as new, so it ranks as the newest.

Kind: process
Home: lint/check_copied_lists.py
