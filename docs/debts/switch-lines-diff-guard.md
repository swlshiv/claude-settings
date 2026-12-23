# A change meant to add only the UTF-8 switch lines is not checked to diff to nothing else

- **What.** A session adding the UTF-8 switch lines (import, call, path line) to many files can clobber newer text in one of them. In the lane that derived the one-home UTF-8 check's scope, a whole-file `git checkout` from an older branch replaced newer main text in `hooks/reply_judge.py` and `lint/report_guard.py`. Only a CI red on a case about that text found it.
- **State.** One incident, 2026-12-22, in PR 5412. The lane then compared every touched file with `origin/main` by hand and found only the expected switch-line differences.
- **Where.** No check yet. A home would be a lint that, for a commit or PR whose subject says it adds only the switch lines, diffs each file against its base and fails on any added or removed line that is not a switch line. `lint/check_red_run.py` `_switch_lines_only` already reads the same shapes.
- **Decision.** `one-utf8-stream-function`, `red-run-trailer-on-test-commits` (item 11).
- **Retire.** A check that goes red on a fixture where one file of a switch-lines-only change also loses a line of main's text, and green on the clean change, runs in CI. The closing PR cites the run with `Retire-run:`.
