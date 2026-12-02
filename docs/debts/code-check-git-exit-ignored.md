# code_check reads a failed git listing as no files

- **What.** `tracked()` in `actions/code-check/code_check.py` ignores git's exit code. When git cannot start or fails, its output is empty, so `tracked()` returns no files. The check then prints PASS with nothing checked.
- **Seen.** Windows, 2026-12-02, in lane `win-lint-repair`'s diagnosis.
- **Where.** `actions/code-check/code_check.py`: `tracked()` at line 118, its `git ls-files -z` read at line 119, called at line 402. `sh()` at lines 27-33 returns the process and never reads its exit code.
- **Where, red cases.** On Windows, 10 cases in `actions/code-check/test_action.py` also fail on main at commit ec852c72db: `CodeCheckCouldNotStart` (class at line 680, 8 cases), `CodeCheck.test_mjs_import_check_fails_closed_when_tsc_cannot_start` (line 496), and `CommentCheckLanguages.test_no_npx_is_red_and_says_the_comment_check_could_not_run` (line 884). Their test-side causes: `path_with()` (line 599) symlinks git, which cannot start on Windows, and `stand_in_path()` (line 656) makes pipx and npx stand-ins with no `.cmd` twin.
- **Decision.** none
- **Retire.** Closes when a red case shows a failing git read as FAIL, not PASS, and the 10 Windows cases pass. Test: `actions/code-check/test_action.py`. Planned lane: `win-code-check-fixtures`, after PR 4162 (the draft on branch `win-standin-programs`) merges. Sim Manager's pick (a), Dec 2, 2026.

Seen: 2026-12-02 x1
