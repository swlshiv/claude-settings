# A CI job carries a name that says what it tests

## Ruling

Owner, 23:53 CST Dec 13, 2026, relayed in the brief of lane `clear-job-names`: "Can all the CI items also get better labels please? Sick of seeing checks 1 checks 2 etc".

- Every job of `.github/workflows/checks.yml` has a `name:` of the form `<OS>: <what it tests> (<i> of <n>)`, for example `Linux: hook suites (1 of 4)`. `<OS>` is `Linux`, `Windows` or `macOS`. The `(<i> of <n>)` part is there only when the jobs of one family are shards. No two jobs share a name.
- Six jobs keep their id as their name: `all-jobs-passed` (its job key is the required check's name, and a name there would change that check), `ci-done`, `queue-deferred`, `scope`, `push-skip` and `nightly-skip` (readers look these up by id).
- A job's id stays the key everywhere that is not a check row: `needs:`, `merge.lintJobs`, `merge.readyChecks` (`<job>:<step>`), `bin/ci-job`, the scope flags.
- A reader that holds an id and looks at check rows or job rows maps the id to the row's name first. The one home of the map is `lint/workflow_steps.py` (`job_names`, `folder_job_names`). A job with no `name:` maps to its id, so a repo that names no job reads as before. A name written with an expression reads as the id.
- Readers built on the map: `ran_job` in `merge/merge.py` and `Host.draft_ready_rows` in `merge/merge_host.py` (through `check_names` and `row_of`, which tries the name, then the id, so a head pushed before the jobs had names still reads), the red-job comment of `actions/ci-done-comment/comment.sh` (its marker keeps the id), and the suite, proof and scope-skip lists of `actions/push-skip/push-skip.py` (so `nightly-skip.py`'s queue read too). `lane-touched-tests.yml` keeps its job ids as names (`touched`, `run`), as the merge tool's draft-run reader expects.

Why: the run page showed `checks`, `checks-2` and so on, which say nothing about what failed.

The tests that fixture a check row against the real `checks.yml` (`lint/test_push_skip.py`, `lint/test_nightly_skip.py`, and the `HOOKS_HEAD` cases of `lint/test_all_jobs_passed.py`) build the row from `job_names` (commit b51598fd0e, which re-pointed them).

Kind: process
Home: lint/workflow_steps.py
Check: `merge/test_job_names.py` (the two merge readers), `lint/test_all_jobs_passed.py` class `JobNames` (the names), `lint/test_push_skip.py` `test_a_caller_that_names_its_suite_jobs_is_matched_by_each_name` (push-skip)
