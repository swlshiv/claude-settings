# A copied list fails the check

## The ruling

The owner typed these words at 14:12 CST, Dec 12, 2026, and they are quoted byte for byte:

```text
"I always ban duplication i. insist pointering at all times how did this pass/exist in the first place with no detection"
```

Rule `building-one-home-per-capability` says each shared thing has one home, and every other place points at it. A change that adds or edits a list whose strings another file already holds fails. The check is `lint/check_copied_lists.py`.

- A list is a Python list, set, tuple or dict (its string keys), a JSON array, or the step names or run commands of a workflow in `.github/workflows/`.
- It is a copy when another file holds a list with at least 80 percent of its strings (`lint/check_copied_lists.py` `SHARE`), and both lists hold 6 strings or more (`FLOOR`).
- The home is the non-test list, else the older file by `git log` (`judge`). A test is never the home of a non-test list. When two test files hold each other, the test is the home, and the line says to move the list to a non-test file and import it in both: 173 of the 330 lines on this tree, so no line tells a reader to import from a test.
- `--base REF` judges the lists the range adds or changes. `--all` lists every copy on the tree and ends with `copied-lists: total <n>`.
- The fix is to import the home or read it at run time. A copy that must stay carries a marker on the line above the list's opener: `# copy-of: <home-path>: <reason>`. `stated_copy` refuses a marker with no reason, and a marker whose home no longer holds the list. JSON and workflow files take no comment, so a copy there is fixed by reading the home.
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

Reads on demand, inside the one process of the check. No hook, no log, no timer, no process left running. One run for each of the last 100 first-parent merges of main: median 0.85 s, mean 1.25 s, longest 8.0 s. The docstring of the check holds the full line and the reader that keeps a run short.

## Replay

On the last 100 first-parent merges of main (Dec 12, 2026), the check passes 91 and refuses 9. In 7 of the 9, a test repeats a list of a module or the workflow, which is the mistake this record names. 2 refuse on a false alarm alone, and 1 more holds one beside a real copy. The three false alarms:

- `.github/stamp.json` `merge.readyChecks`, 17 of 20 names held by the workflow. A JSON array cannot carry a marker.
- `hooks/test_precompact_handoff.py`, 6 of 6 keys of a hook payload dict, held by `hooks/test_checks_never_raise.py`. Two tests each spell the same payload fields.
- `hooks/test_precompact_handoff.py`, 5 of 6 words of a `git rev-parse` call, held by `merge/test_merge.py`. No list is the home of a call.

## Limits

- Not built yet: the CI steps that run the check. They wait for the pull request that changes the workflow.
- A JSON array cannot say it is a copy, so a change that edits `.github/stamp.json` `merge.readyChecks` is refused. That list is a deliberate selection of workflow step names. Open: how a JSON list says it is a copy.
- A marker whose home drifts is caught when a range touches the marked list. An edit to the home alone does not judge it again.
- Python, JSON and the workflow are read. JavaScript, shell and Swift lists are not.
- A file that git moved reads as new, so it ranks as the newest.

Kind: process
Home: lint/check_copied_lists.py
