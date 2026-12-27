# Lane `lane/ready-pass-faults`: three faults of the ready pass that cost a session a round or tell it something false

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: the head of lane/ready-rows-once (pull request 5944, the same files) while that is not on main, else today's origin/main.

Three debts on main, each with its place, its decision and its retire line. Read each record whole.

1. **docs/debts/clash-hides-ready-checks.md.** An open-PR clash that fails or reads unknown stops each ready check after it, so every clash costs one more round. The clash read runs first on purpose (decision lanes-run-no-full-ci-job, 2026-12-01: pull request 4119's pass spent 1,140 s on ci-job runs before a clash refused it). A fix keeps that saving: after a counted clash the pass still refuses, but the checks that read what CI has already run (no ci-job run, seconds) still print their verdicts, and the ones that would start a long run say so and are not run. Settle in the plan which rows are cheap, from the code, with no copied list.
2. **docs/debts/ready-count-reads-wrong.md.** `merge N --ready` printed "2466 skipped" for a q_max test step whose log says 5772 passed, 6 skipped, 0 failed. Trace it: `step_verdicts` and `STEP_LINE` also match a log line that starts with `skipped`. Build the fixture from the shape of a real log of such a runner (node's test runner prints one line per skipped subtest; read which runner q_max uses in /home/user/q_max), and name the number's source before you fix it.
3. **docs/debts/ready-also-fails-false.md.** The base read said that q_max's invariant check also fails on commit 4cd6df850, where it passes in a clean checkout. The read runs the check once, alone, in a detached worktree of the merge base. Find what that worktree lacks (untracked files a check needs, installed packages, a branch name, a remote ref, history). A base read whose worktree cannot run the check must say unknown, never "also fails on".

**Files.** merge/merge_ready_pass.py and what the plan proves is needed beside it, with the suites that the records name. Hands off merge/merge_confirm.py and .github/scripts/cancel_closed_pr_runs.py (pull request 5936 holds them).

**Records.** Each debt rewritten in place: what is fixed, and a Retire line that names the one test case that closes it. No debt is deleted here: a debt is judged by its text on main. Decision lanes-run-no-full-ci-job in place, where a sentence is false after the fix.

**Done when:** each case that the records name is red first and green after. Controls: a clash still refuses; a pass with 0 skipped prints no count; a check that truly fails on the base still says so.
