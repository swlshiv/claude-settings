# Pick: guard-split slice 2, the pre-slot reach map (Dec 5, 18:03 CST)

Lane's message, word for word:

Slice 2's premise fails (read-only Explore haiku, 18:02 CST; I did not re-read each line). Debt docs/debts/pre-slot-reach-map-in-prose.md says `suites_for_paths` (hooks/mutate_guard.py:5390) is the one code home of the path-to-step map. It returns test file names only. Three code homes already answer "which paths reach which steps": .github/scripts/ci-scope.sh:73-214 (flags), bin/ci-job `reached_suites` (:1460, reads each step's own `if:` and the diff, no table) and merge/merge.py:4534 `MUTATE_TEST_FILE`. A fourth table in mutate_guard.py breaks one-home-per-capability. The three prose sentences (decision lanes-run-no-full-ci-job, line 76) are quoted by no code or test, so moving them breaks nothing.
Two prose rows do not read as path rules in code: Debt retire runs on every pull_request, Deny checks never raise on every code PR, and the git_reads.py row cannot differ from the hooks/ row (ci-scope.sh:101).
Options (the outcome protected: a lane following the prose runs the wrong steps):
(a) One presence case in lint/ (not mutate_guard.py): each prose row's `<job>:<step>` exists in checks.yml, read with lint/workflow_steps.py. Catches renames, the real drift. Small; the prose rows stay.
(b) Drop the three path sentences; the list says "run the steps `bin/ci-job` reports reached". Smallest, and it is step:pre-slot-checks-on-final-head's own goal. Loses the written path rows.
(c) Build the table in mutate_guard.py as the debt says. Largest; needs your word on whether each row is CI reach or a lane pre-slot choice, and a fresh reviewer (program logic).
My lean: (b), with (a) only if you want the rows kept.

Sim Manager's lean: (b), and retire the debt pre-slot-reach-map-in-prose in the same PR (its premise fails), if the three sentences carry no owner ruling. Open check: does `bin/ci-job` have a mode a lane can run before the slot to print the reached steps, so (b)'s sentence names a real command?

## Refuter verdict

(appended below)
Refuter (opus) 18:06 CST: REJECT (b). bin/ci-job has no cross-job "reached steps" command (one job only, bin/ci-job:1697; --lint --plan skips non-Ubuntu jobs :1970, :1992); its reached_suites counts only a suite's own file or an `_UNDER_TEST:-` path (:1439-1470), which brings back the PR 4259 miss; CI's own reach (ci-scope.sh:101-102) is far wider than the rows, which are the lane's first-run choice. (a) is not needed: a renamed step already fails loudly when run (bin/ci-job:1723-1727). The three sentences hold no owner ruling (lanes-run-no-full-ci-job.md:76, Pick 3).
TAKEN 18:07 CST, the Sim Manager's pick, not an owner ruling: retire debt pre-slot-reach-map-in-prose (its premise fails: suites_for_paths maps files to mutation suites, not CI steps), keep the prose rows, build nothing new. Slice 2 is that docs-only PR. A real cross-job reach mode in bin/ci-job is new program logic: a note on step:pre-slot-checks-on-final-head, not built now.
