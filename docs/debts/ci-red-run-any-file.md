# CI red run refused for an unlisted test file

- **What.** `Red-run: ci-pending: <file>` lets CI prove a red run only for a file that `.github/scripts/suite-seconds.json` lists. That table lists a file whose one whole run takes more than a minute on the slowest leg. Any other test file needs a red run made locally, also while the load brake holds local runs. A wrong line cannot be repaired by a later commit, and nothing refuses such a commit before its push. On 2026-12-23 a lane pushed one for `hooks/test_precompact_handoff.py`, an unlisted file. CI had shown the cases red (run 51309780181) and still refused the line, so pull request 5498 replaced 5492 on a clean branch.
- **Where.** `lint/check_red_run.py`, its read of the table. Sightings: `lint/test_gh_shim.py` (2026-12-18, 23 tests, 26.3 s in WSL) and the lane above.
- **Decision.** `lanes-run-no-full-ci-job`, its pick 4, the guard. The one-minute cut is a session's pick, not an owner ruling (decision `outsider-fixed-numbers`). Owner, 2026-12-18 10:55 CST: he reads the rule as meant to allow CI proof for any test file, to keep long runs off local machines. Open question for the owner: should CI proof cover any test file? Unmeasured: how many test files would move to CI.
- **Retire.** The owner answers the question. On a yes, `lint/test_check_red_run.py` gains a case where an unlisted file passes with a ci-pending line. On a no, a commit or push that carries such a line for an unlisted file is refused locally.

Seen: 2026-12-23 x2
