---
id: pending
slug: mutant-anchor-census
---

# Each mutant anchor sits exactly once, and CI reads the tables

## The ruling

A mutant names an anchor: the exact text it replaces, and a required case name: the case that must fail when the mutant runs. Two tables hold mutants: `MUTATIONS` of `hooks/mutate_guard.py` (the guard table) and `MUTATIONS` of `janitor/mutate_sweep.py` (the sweep table). The census, `lint/check_mutant_anchors.py`, fails when an anchor is gone, sits more than once, or names an unknown target, and when a required case name is one no test file can print.

- It imports both tables and keeps no copy. The guard table is the literal rows plus each row file in `hooks/mutants/` (decision `mutants-one-file-per-rule`).
- A guard-table "guard" or "audit" mutant is found across the guard modules by `find_anchor` in `hooks/mutate_shared.py`. No match is stale. Two or more are ambiguous.
- Any other guard-table target is read in its own file (`TARGETS`). The anchor must occur there once.
- A sweep row names one file in `SOURCES`. Its anchor is matched in that file by `find_anchor`. A row whose target is not in `SOURCES` is unknown.
- A row needs the five fields the mutation run reads (label, anchor, replacement, target, required name). A guard row with no required field, a sweep row with fewer than five fields and a row whose required name is empty are each one `FAIL` line: the mutation run refuses them.
- The required name is judged against the test files (`hooks/test_*.py`, `tests/guard/*.py`, `janitor/test_*.py`, `lint/test_*.py`, `merge/test_*.py`), each parsed once with `ast`. A mutant counts as killed when a FAIL line of its suite holds the name (`names_required` in `hooks/mutate_shared.py`, a substring match that the census imports and does not copy). So the census asks whether a literal, a def name or the first line of a test's docstring holds the name, or a template does: a `%s` or `{}` hole, an f-string field or a part that is not a literal holds any text, and `+`-joined pieces and a literal repeated by a count read as their joined text. A bare name fills with its text when every test file that assigns it at module level gives it the one literal. A name may also carry a leading `<label>: ` that a helper adds at run time, so it is tried with that cut off. A template matches only where the name starts and ends in literal text, or where the name starts or ends in the text of a hole and that text is a stretch of a literal of the same test file (the suites build case names from tables and loops). A name only a template's own first or last hole could print, whose hole text is no literal of its file, is `unknown:`. A comment holds no name: a name only in a comment is not found. A template of holes alone matches nothing.
- A name no test file can print is one `FAIL` line naming the label and the required name. A test file that cannot be read or parsed (not UTF-8, a syntax error) makes each name that no other file holds an `unknown:` line, never a pass and never a fail.
- It prints one `FAIL` line for each bad mutant. The line names the label and the target, and the file or folder searched, when it searched one. A sweep line also names `janitor/mutate_sweep.py`. A row with too few fields prints `FAIL malformed row`, naming it `label (row N)` when it has a label, or `row N` (0-based) when it has none, and its table; any failing run ends with the closing line `mutant anchor census failed: N of M mutants have a bad row or anchor`. The run then exits 1. With no bad mutant it prints each `unknown:` line, then `PASS mutant anchor census: N mutants, U unknown` and exits 0. The unknown count U is always printed, even when it is 0.
- It does not check the mutant file names. The mutation runs do.
- CI runs it as step "Mutant anchor census" of the checks job. The step runs on a pull request that changes code, and on every run that is not a pull request. The step is also in `merge.readyChecks` and in `merge.readyDiffChecks` of `.github/stamp.json`, so `bin/cheap-lints --diff` runs it on a lane's own tree, and a lane runs it before it goes ready.
- The fixture suite `lint/test_check_mutant_anchors.py` runs as the step "Mutant anchor census fixture suite". Each case builds its own guard folder, target file and `janitor/sweep.py` in a run folder, and sets its own tables. Each fail case holds a clean mutant in the same table and checks that the clean one is not reported.

## Why and harm

Mistake: note `guard-env-return-named-anchor` (a guard anchor matched twice, so no mutant could target that function). Pull request #3782 (the census pull request) added the census so the next such anchor shows in the checks job. On 2026-11-25, two dead sweep anchors passed the ready check. The ready checks run the census, not the sweep mutation run, which is the one that stops on a dead sweep anchor.

A stale required name turned a mutate job red on pull request 4359 because the census did not read names.

Harm: an anchor that matches nothing makes a mutant that mutates nothing. An anchor that matches twice makes a mutant that mutates the wrong spot. The mutation runs read each anchor too. The guard run stops on a stale or ambiguous anchor for a guard or audit mutant. For any other guard target it stops on a stale anchor only. The sweep run stops on a stale sweep anchor only. Either way `replace(old, new, 1)` then changes the first match, which may be the wrong spot. The census reads the staleness and ambiguity of every row in both tables. A required name that no case prints makes a mutant that no case can kill: its mutate run reads the mutant as a survivor or as killed for the wrong cause, and the job goes red.

Cost: it runs once in each pull request run that changes code, once in each ready check of a draft step, and once in each `--diff` run of a lane (unmeasured: no test counts the runs). It reads each target file, each sweep source file and the guard modules, parses each test file with `ast` at most once, starts no child process, and writes no log and no file, so no log has a reader to name. Measured on one Windows 11 PC (24 logical CPUs, Python 3.14.4) on 2026-12-05, 5 runs of `python3 lint/check_mutant_anchors.py` took 25.7 to 28.6 s, of which about 10 s was the scan of 360 test files holding 21.6 MB of source and about 13 s the anchor read, against 0.8-1.9 s on one Mac on 2026-11-25, and it is not pinned by a test. The fixture suite `lint/test_check_mutant_anchors.py` builds its cases in its run folder and removes that folder at teardown, and each of its cases that runs the census over a copy of the tree pays for the scan.

## Known limits

- The census reads the anchor and the required name, not whether the named case fails when the mutant runs. A mutant whose anchor sits once can still survive every case, and a name some test file can print may be printed by a case that does not run in that mutant's suite. The mutation runs judge that.
- The name read is a static one. It finds a name a test file can print, and it does not run the suite. Text a suite builds from a call, a slice of a variable or a loop variable counts as a hole, and a hole whose text is a stretch of a literal of the same file passes. So a name that matches a template through such a hole can pass while its case is gone, and a renamed table row that leaves its old text as some other literal of that file still passes. A bare name that a test file binds some other way (a loop, a parameter) is a hole in that file. A name that matches only the open first or last hole of a template stays `unknown:`.
- The census reads two tables, the guard and sweep tables. `lint/test_all_jobs_passed.py` has its own mutation tables (`MUTATIONS`, `DAILY_DEFECTS`, `CHILD_MUTATIONS`, `CHILD_ACTION_DEFECTS`), and its `CHILD_FALSE_ALARMS` has the same row shape. Its tests check that each anchor still occurs. Only `DAILY_DEFECTS` also checks that its anchor occurs once. `hooks/mutate_shared.py` is the helper, and `hooks/mutate_js.mjs` makes its mutants from a parse tree.

Kind: process
Home: lint/check_mutant_anchors.py
