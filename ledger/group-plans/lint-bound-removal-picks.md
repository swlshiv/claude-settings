# Lint bound removal: two picks (step lint-seconds-3600-in-merge-merge)

Lane: lane-worker (PC). Asked 08:10 CST Dec 6, 2026. Plan by a Plan agent, refuter REVISE taken by the lane; both read main d598a4b9.
Governing: ruling own-lint-bound-c-4115-first (owner 00:51 CST Dec 6, "c: merge PR 4115 (5400 s) first, then remove the bound under a."; PR 4115 merged 747d328633 07:15 CST Dec 6); ruling r3 (owner 14:24 CST Nov 10, "Local tools use the silence stop only", docs/plans/restart-plan.md:218); decision hang-stop R2; owner 102a (15:30 CST Dec 4: CI touched-tests job runs with no cap).

## The lane's questions, word for word

Q-D1. Goal: remove the merge tool's lint time bound (ruling own-lint-bound-c-4115-first) without letting a stray time limit cut a lint before its verdict. Problem (rule): hooks/guard_stream.py rule check-timeout reads tool.LINT_SECONDS; once the bound is gone it must say what a Bash time limit on `merge --lane-lint` means, and the plan found that if the attribute is merely deleted the rule returns None and refuses nothing, including the foreground limit main refuses today. Based on (ruling): r3, owner 14:24 CST Nov 10, "Local tools use the silence stop only" (docs/plans/restart-plan.md:218); (read): guard_stream.py:667-735. Departs from: main refuses a limit shorter than LINT_SECONDS plus the pushed-head wait (3900 s now) — change: no figure at all.
 a) Refuse any lane lint that sets a time limit, foreground or background (Recommended). Gain: no run is cut before its verdict; rule no longer loads the merge tool. Lose: a background run that today passes with a long limit is refused (unknown whether the Bash tool enforces a limit on a background run).
 b) Drop the background half only. Gain: no new refusals. Lose: loosens the guard; a background cut stays possible.
 c) Keep a figure. Gain: no guard change. Lose: goes against r3.

Q-D2. Goal: same. Problem (rule): a touched test whose file name contains `mutate` is skipped by the 600 s hang stop (HANG_DEFAULT_SKIP in bin/ci-job); with the bound gone it has no stop at all. Based on (ruling): r3; owner 102a 15:30 CST Dec 4 already let the CI touched-tests job run with no cap. Departs from: main stops it at 5400 s — change: never.
 a) Accept no stop for those tests (Recommended). Gain: no healthy mutation run is cut. Lose: a hung one runs until someone stops it.
 b) Keep a 5400 s row for them alone. Gain: a net. Lose: a fixed number again, against R2.

## Refuter a16f3123735eed2ab (opus), 08:12 CST Dec 6

Q-D1 AGREE (option b reopens the background-limit incident, docs/decisions/background-check-through-verdict.md:18; option a needs guard_stream.py:673-675, 719-725, the decision text and tests/guard/s06590-stream.py:276 moved in the same change; c is ruled out by own-lint-bound-c-4115-first). Q-D2 REVISE: premise wrong in scope. Lane lint's touched-tests stage does not run through bin/ci-job; its only stop is LINT_SECONDS (merge/merge.py:4756, 4779; `sh` sets no VERDICT_HANG_SECONDS, merge.py:478, 507-521), so removing the bound leaves EVERY touched test with no stop. Revise: run touched tests through the hang stop with ci-job's hang_default as its one home (R2, hang-stop.md:7; r3); keep option a for the mutate files only. Unmeasured: whether a quiet but CPU-busy mutation run trips the hang stop at all (hang-stop.md:11), so the mutate skip may be unneeded.

## Taken (the Sim Manager's picks, not owner rulings), 08:13 CST Dec 6

- Q-D1 a, with the refusal remedy text, decision background-check-through-verdict and tests/guard/s06590-stream.py:276 rewritten in the same change.
- Q-D2 revised: lane lint's touched tests run under the hang stop (ci-job's hang_default, one home); the mutate files keep main's skip (no stop). A measure of whether a busy mutation run trips the hang stop is a note for later, not this change.

## Sim Manager's lean (before the consult)

Q-D1 a, Q-D2 a. Reason: both follow r3 and the owner's 00:51 option c ("remove the bound"); Q-D1 a only adds refusals (no safety hole); Q-D2 a matches 102a for the CI job. Both are undoable by a later PR. If taken, they are the Sim Manager's picks, not owner rulings, and are reported to the owner.
