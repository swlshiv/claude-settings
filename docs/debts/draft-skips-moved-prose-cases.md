# A draft that edits a shared test fixture skips the moved prose judge cases

**What.** The prose judge split (decision `merge-split-by-family`, the merge tool's family split) moved its test cases out of `merge/test_merge.py` into `merge/test_merge_prose_judge.py`. A draft pull request that edits only a shared fixture in `merge/test_merge.py` (`put`, `record`, `put_base_config`, `head_takes_base`, `Env`) no longer runs the moved cases. Measured with the draft run's own reach function: on origin/main, an edit to each of these fixtures reaches two moved classes, `ProseJudge` and `ProseJudgeVerdicts`. On this branch it reaches none. The merge queue still runs the moved cases on Linux, in two shards (`checks-merge-git` and `checks-merge-git-2`). On Windows the merge queue runs shard 1 of 10 only (`checks-windows-merge`). Shards 2 to 10 run on scheduled and manual runs only. Each further family split moves more cases out of the draft's reach.

**Where.** `.github/scripts/touched-tests.py`, the draft run's selector. It skips `merge/test_merge_prose_judge.py` as a HEAVY suite and logs the skip with its reason. It runs that suite whole on the Linux and Windows legs only when the draft edits that file (`PLAIN_HEAVY`). Its class units come from `merge/test_merge.py` alone (`CLASS_UNIT_SUITE`, with `reached_test_classes` in `hooks/mutate_guard.py`). `REACHED_SUITES` lists no prose judge suite.

**Decision.** `draft-until-reviewed` (every PR opens as a draft, and a draft runs the lint jobs and the touched tests).

**Retire.** The draft run lists each moved class that a fixture edit in the test_merge file reaches, on the Linux and Windows legs. The closing case in `lint/test_touched_tests.py` checks that a fixture edit lists `ProseJudge` and `ProseJudgeVerdicts` on both legs.
