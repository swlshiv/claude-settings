# Mutation jobs first run in the merge queue

**What.** On a base with a merge queue, the guard mutation job and the Windows janitor sweep job start on the queue run, the daily schedule run and a manual run. They start on neither the draft run nor the ready run. Checked by me: both job `if:` clauses end in `pr_full != 'false'`, and `pr_full` is false for a pull request whose base has a merge queue (`.github/scripts/ci-scope.sh`, header line 7). So a mutant that survives shows first in the queue. The brief's session saw this on PR 5601 and PR 5585: both had green ready runs and went red in the queue on "Linux: guard mutation test" and "Windows: janitor sweep" (run 51525717794, Dec 24 2026, 00:45 CST). Unchecked by me: the PR numbers and run result, since no `gh` call ran. The cost is a red queued pull request after the ready checks read green. Such a pull request is then hard to clear (see `take-out-refuses-building-pr`). Same mechanism as `page-suite-first-runs-in-queue`.

**Where.** `.github/workflows/checks.yml`: job `checks-mutate-guard` (name "Linux: guard mutation test", line 4059) and job `checks-windows-sweep` (name "Windows: janitor sweep", line 5469), both in their `if:` clauses. `.github/scripts/ci-scope.sh`, the `pr_full` rule.

**Decision.** `child-ci-split` names the same `pr_full` skip for the mutation report: a draft and a ready run with a queue skip it. `draft-until-reviewed` sets the draft run's scope.

**Retire.** Fix ideas, not chosen: run the touched mutant families on the ready run, or let the ready run start both jobs. No test file yet.

Seen: 2026-12-24 x1
