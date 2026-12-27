# Lane `lane/rollup-wiring-strict`: the strict run checks a child repo's rollup job by code

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: `git fetch origin main lane/child-reads-2`; branch from origin/main when pull request 5942 is on it, else from the head of origin/lane/child-reads-2 (reviewed, in the merge queue; it edits the ci reads of the same probe). Keep its commits.

**Why.** Each repo has one job, `all-jobs-passed`, that GitHub requires before a merge. A job left out of its `needs` can be red and the pull request still merges. lint/all_jobs_passed_rules.py holds a checker for a child's workflow (`child_problems`), but the strict run never calls it: today a reader grades two hand rows (ci-rollup-job, ci-rollup-needs). The child's own CI runs the checker only when it passes the optional input `workflow:` to actions/all-jobs-passed, and none does. The owner, 14:57 CST Dec 26, 2026, on the list of such holes: "ull already have my approval to tackle that full list + mechanically resolving it so things dont ever fall out of compliance". The list: /tmp/claude-0/s/536499221305/scratchpad/qs/unchecked-list.md; read Hole 8 and Critic 5 there. The debt: docs/debts/child-rollup-wiring.md.

**The work.**
1. The strict `ci` group calls `child_problems` on each child workflow that holds the rollup job, on the raw text. No second reader and no copy of its rules.
2. It asks for the `workflow:` input of the shared action too, so that the child's own CI checks its wiring on each change. Say in the plan which of the two is the guard and which the backstop, and whether both are worth their false alarms.
3. A rollup written by hand, without the shared action: say whether it is a gap or unknown, from what decision all-jobs-passed or skill ci-hygiene says today.

**Judge the real hits by hand before it blocks.** Known: mailaudit checks.yml, a call at line 567 and job `milestone-proof`, which runs on a ready pull request and is left out of `needs`, with a comment that this is on purpose. Read whether the checker has a way to state such an exception (a named exception with its reason); if not, the plan says what is honest: a stated exception in the child, or a gap that the child must mend. No allow entry in the shared tool for one repo.

**Files.** lint/compliance_probes.py: a new function and its call in the ci group, touching no neighbour line where that can be helped. New cases stand in their own test class of lint/test_compliance_probes.py. lint/all_jobs_passed_rules.py only for a true fault of `child_problems`, with its own suite.

**Records.** Rewrite the debt child-rollup-wiring in place so that its Retire line names that one test class; keep its Holes line; do not delete it (a debt is judged by its text on main). Where the rule is now read by code, the two hand rows go or shrink: they belong to the compliance session, so name the change in the report and leave their files alone. The skill's audit items 1 and 2 of ci-hygiene, and the group table of compliance-check, change only where a sentence becomes false.

**Cost.** One more read of files that the ci group reads already. No network.

**Done when:** each breach is red first (a job left out of `needs`, a rollup with no `always()`, a rollup that echoes ok, the shared action with no `workflow:` input); controls pass (the shared form as the ci-hygiene snippet shows it, a job that runs only on a schedule, a job of another workflow); the group runs on the six child clones and the report lists each hit with its judgement.
