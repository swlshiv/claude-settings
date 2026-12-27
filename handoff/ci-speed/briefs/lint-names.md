# Lane `lane/lane-lint-names-unrun`: a lane lint pass names what it did not run

Files: bin/ci-job, lint/test_ci_job.py, merge/merge.py, merge/merge_lane_lint.py and their suites; note `docs/notes/lane-lint-skips-npm-test.md` (delete it when the fix covers it).

In a private repo with hosted CI off, a lane-lint PASS is the only gate before a merge, and it can pass with no test run and no word about it. The owner's rulings: decision `private-repos-no-ci` ("The one gate under "none" is a lane-lint PASS on the live head", 2026-12-07 20:12 CST) and decision `lanes-run-no-full-ci-job` (a lane never runs a whole CI job locally). So this lane PRINTS; it runs nothing more and refuses nothing more.

1. `ci-job --lint` prints one line `not run: <job>: <step name>` for each `run:` step, in any job that CI would run for this diff, that is neither a lint step it ran, nor an install or setup step it knows, nor a step that readyChecks or lintSuites already ran. No guess at what a test is: it names the step. A job whose `if:` it cannot evaluate gives one `not run: <job>: unknown if` line. A shared lint action (`ste-lint`, `code-check`, `zizmor`, `claude-md-cites`) in a job outside `merge.lintJobs` gets its own line with the fix: `add "<job>" to merge.lintJobs`.
2. `merge/merge.py` (near 1641) keeps only `skipped` names on a PASS today, and `merge/merge_lane_lint.py` (near 673 and 747) prints a PASS and a cached PASS with none of them. Carry the `not run` lines into the PASS text, the saved pass and the cached pass. Cap the print at 12 lines and then `and N more`, never silent.
3. A report-only warning that a shared action prints during lane lint (claude-md-cites has two) must show under the PASS too.
4. `--touched-tests` reads unknown in every child because it looks for the child's own `.github/scripts/touched-tests.py` (merge_lane_lint.py:412). When the child has none, use the shared selector in `actions/touched-tests` with the child's `REPLAY_PROFILES` entry (hooks/mutate_guard.py). Prove it on a clone of ios-adblock or q_max under scratch.

Try the result on scratch clones of degen, home and q_max and put the printed lines in the report.
