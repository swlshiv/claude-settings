# A check can live in a test_ file, and the glossary permits confusing wording

**What.** A whole-tree check can live in a test_ file and still be named a check. The glossary `check` row reads "a lint, test or CI job", and no glossary row names `test`. The step pin reads only the last word of a CI step name, so 15 test_ files that `.github/workflows/checks.yml` runs in steps named with "check" pass, because their names end in "suite". PR #4722 (merge 3b206c5626, naming-one-table) added `lint/check_retired_names.py`, `lint/check_no_window_spawn.py` and `lint/check_all_jobs_passed.py` beside their test_ suites, removed no file, and added that pin. Read on origin/main 2a3b98514d. Harm: a reader cannot tell a check from a suite by its name.

**Where.** `GLOSSARY.md`, the `check` row (line 43). `lint/test_checks_step_scope.py`: the comment at line 1938, which lets a whole-tree check live in a test file (it names lint/test_no_window_spawn.py), and the pin `test_a_step_named_check_runs_no_test_file` (line 1015), which reads the last word of a name. The 15 test_ files and their CI steps in `.github/workflows/checks.yml`: lint/test_spot_check_pack.py, lint/test_check_ios_mockup.py, lint/test_report_guard_sheet_check.py, lint/test_stale_cites.py, lint/test_check_cut_lists.py, lint/test_checks_step_scope.py, lint/test_check_landed_dirs.py, lint/test_start_check_wiring.py, hooks/test_cc_version_check.py, hooks/test_waiting_export.py, hooks/test_page_link_check.py, hooks/test_start_check.py, hooks/test_checks_never_raise.py, hooks/test_checks_never_raise_reach.py, skills/waiting-page/test_page_grant.py.

**Decision.** none. The owner's rulings are under Ruling below.

**Retire.** Reword the glossary rows. Drop the allowing words at line 1938. Make the pin read every word of a step name. Rename the 15 test_ files that run as checks, and re-point their readers. Red case in `lint/test_checks_step_scope.py`: a CI step whose name holds the word check and runs a test_ file is red, whatever its last word. Written at close, that case fails on the current code, where the pin reads only the last word.

Seen: 2026-12-16 x1

## Ruling

- owner, 2026-12-12 14:10 CST: a check in a test_ file is not permissible, and the glossary permits no confusing wording.
- owner, 2026-12-16 20:04 CST: pick both, the names he sees and the file names.
