# A full run by hand is not repeated on proven work

## The ruling

Owner, 2026-12-30 23:30 CST, typed in the banchi lead session and relayed by mail: "mechanize this correction in ur repo ... its a gap that u did this extra run shennanigan sutff"; 23:34 CST: "gotcha do so asap". It serves rule `roles-each-layer-proves-once`.

- The shared action `actions/full-run-once` answers `skip=true` to a run started by hand when a hand-started run already ran the heavy jobs green on the same files, or on the head that this commit only joins with the default branch.
- The heavy jobs are those the merge queue runs in place of a pull request, read from the caller's workflow (`queue_proof_jobs`). No caller lists them.
- A run on the default branch, a commit already in it, `again: true` and any failed read run in full.
- The newest hand-started run that ran a heavy job decides: a red one ends the proof.
- A head with no green full run still gets one by hand.

## Why in CI and not in the guard

The guard `dispatch-pr-head` reads the typed command. It does not see a `gh workflow run` inside a script file, or a press in the GitHub web page. The action reads every hand-started run.

The empty-commit route of decision `dispatch-not-on-pr-head` keeps the same files, so on proven work its run skips the heavy jobs. `again: true` runs them.

## The incident

banchi, 2026-12-29 to 2026-12-30: 21 full runs by hand on a throwaway commit (a pull request head joined with main), each before the merge queue ran the suite. In 13 of the 21 the head already had a green full run by hand (measured 2026-12-30, GitHub runs and jobs reads).

## Cost

A run by hand adds a full checkout, a read of the earlier runs, a read of the jobs of each run whose files match, and for a join a `git merge-tree` for each default-branch commit the head lacks. Other events run no checkout and no read. No file kept, no process left.

## Limits

- Only the newest 100 completed hand-started runs are read. An older proof is not seen, and the run goes on in full.
- A join that conflicted is not a join: the run goes on in full.
- A first full run on a join of an unproven head is not skipped, also when the merge queue will run the same suite.
- A repo gets this only when its workflow calls the action. claude-settings does not: its run by hand holds macOS jobs that the queue does not run.
- A skipped run shows a green `all-jobs-passed` on a commit whose files were not run when it is a join. Where main has no merge queue, the merge tool already takes a proof under clean merges of main.

Kind: process
Home: actions/full-run-once/full-run-once.py
