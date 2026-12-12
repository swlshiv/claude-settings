# Build brief: the feedback guard's home reads (step:judge-timeout-under-load, Act 1)

Repo: C:\Users\ShivamSemwal\Clones\claude-settings (public). Branch slug: `feedback-guard-home-reads`. One draft PR.

## Why
The end-of-turn feedback guard (hooks/feedback_guard.py, the 7th Stop hook, 60 s limit at settings.json:188-189) is killed by the app while it does git reads. Each ruling and task item's home is checked by `value_resolves` (hooks/ruling_home.py:374-428): one for-each-ref plus one cat-file over every ref (3,745 refs), with no memo between items. Measured Dec 3, 2026: one cat-file over all refs 2.96 s and 3.5 s (n=2); 21 ruling items in one inbox; 155 kills of that hook in 6 hours in one session, each a 61 s wait.

The owner's words: 18:03 CST Dec 3, "what's the status on these timeouts being resolved even my mac is seeing them time out under decent load"; 18:14 CST Dec 3, "right after merging the lucidity check it needs to also land this with its own subagents".

## Read first, whole
`C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-timeout-under-load-plan.md` (the plan; build its Act 1 only) and `...\group-plans\judge-timeout-under-load-plan-refuter.md` (verdict: revise; its changes are folded in below). In the repo: docs/map/ for the hooks, docs/decisions/test-practices.md, docs/decisions/owner-feedback-inbox.md.

## What to build
1. In hooks/ruling_home.py: one function that resolves all of a Stop's homes. It makes one cat-file against the fast refs, then one for-each-ref plus one all-refs cat-file for the misses only. `value_resolves` keeps its API and reads a per-process memo. No verdict changes: every fast ref is already in the list the slow path searches.
2. Fast refs: `refs/heads/main`, `refs/remotes/origin/main`, and for step paths the record branch ref, read from its constant (`STEP_REF` in hooks/override.py:204); never copy the ref string.
3. hooks/feedback_guard.py (`Homes`, about :459-590): prefetch once per Stop.
4. Keep the model reply's two time fields. `invoke_model` in hooks/decision_watch.py (about :731) gets `duration_ms` and `duration_api_ms` in the reply envelope and drops them: write them on the line it already writes, so real judge calls show start-up time against API time. No new log, no new file.
5. Records: the cost line in decision owner-feedback-inbox (git starts per Stop: at most 3 beyond the root read), and docs/map/hooks.md if it states that cost.

## Tests, red first (test-author)
- hooks/test_ruling_home.py: `case_value_on_main_skips_the_all_refs_batch` (no for-each-ref; one cat-file with 2 or fewer input lines; red on main). Controls, green on both: `case_value_only_on_side_branch_still_resolves`, `case_missing_value_still_false`. A step-homed item resolves with no all-refs batch (red on main).
- hooks/test_feedback_inbox.py CostTests (about :5939): `test_a_stop_with_many_ruling_homes_starts_git_a_fixed_number_of_times`: 30 items homed on main, 3 or fewer git starts beyond the root read (red on main, about 60). Use the existing `git_counter` and `stop` helpers.
- Keep `case_batch_check_single_process_call` as it is.
- A case for the two time fields on the line `invoke_model` writes.
- Count process starts; no wall clock.

## Not in this PR
Act 2 of the plan (judges get the time left under the kill): it waits for a count of silent kills or the owner's answer on the judge hooks' limits. No change to any hook's timeout number.

## Failure classes
A verdict that changes (a home that resolved before and does not now, or the reverse); a memo that caches a failed git read as "missing"; a repo whose default branch is not main (it must take the slow path and stay correct); a copied ref string.

## Done check
`verdict python -m pytest hooks/test_ruling_home.py hooks/test_feedback_inbox.py -q` passes with the new cases; the quick lints pass on the diff.

## Report
25 lines or fewer: what changed, the red run's proof, git starts per Stop before and after (counted), what is unverified.
