**HOLDS WITH CHANGES** (this is `revise` on the Refuter line). No premise fails. The one unknown is now measured, and the result removes a lane.

Brief check: the brief holds only the task brief and the plan, by path. It has no extra parts.

**Premises** (verified at origin/main 6ada05f809; the checkout is on main and HEAD equals origin/main)
- P1 holds. `settled` ends the wait only on a passed rollup job (`hooks/ci_wake.py:374-393`), and on a repo with no rollup job it returns `bool(runs)` (`:388`). `GOOD` counts skipped as good (`:66`). All three cited commits are on main (fe92fc7e8c, 0d0dba6eeb, 5f15d11b63).
- P1's unknown is now measured by REST on q_max, the only local repo that skips jobs on drafts and has no `all-jobs-passed` job:
  - Run 43851887618 ("checks", a draft-era run) has conclusion `skipped`, and all 11 of its jobs are skipped.
  - Since 11-15, q_max has 28 "checks" runs: 25 skipped, 2 success, 1 failure.
  - None of the 17 success runs in the last 100 has every job skipped.
  - So an all-skipped run is dropped at `ci_wake.py:420` and `:436` before any verdict. A is closed on q_max as well.
- P2 holds. `docs/decisions/ci-wait-reads-run-status.md:20` ends with "A head whose only runs are skipped reads 'no run yet'". Gripe 17's SORTED tag is stale.
- P3 holds.
  - `base_read_phrases` is at `merge/merge.py:5387`, and `bin/cheap-lints` lines 16-17 print its phrase.
  - "Silent undo check" is a ready check in `.github/stamp.json:10`. Commits 084facee68 and 01b9b983ba are on main.
  - `docs/decisions/lanes-run-no-full-ci-job.md:59` already names this incident (pull request 3856) as the mistake the base read guards.
- P4 holds. `claude-settings-gripes-owner-decisions.md:99-100` settles the stacked-merge item.
- P5 holds. Item B's leftover sits in `hooks/guard.py`: `brief_claim_gaps` at `:4602`, the claim verbs at `:4391-4419`, and the builder and test-author scope at `:4390`.
- P6 holds. Pull requests 3815, 3820 and 3856 are merged (REST).
- Plan claims I checked that also hold:
  - Accepted limit at `docs/decisions/brief-claim-has-probe.md:26`.
  - Test cases at `hooks/test_ci_wake.py:621-622`, `:1028`, `:1145`, `:1156`, `:1181` and `:1226`.
  - The draft conditions at q_max `gate.yml:113` and `:206`, and `tiers.yml:112`.

**Simpler route**
1. Close item A now. Step A0 is done (the measurement above), so drop the lane `ci-wake-all-skipped`, its red test, and Risk 1 (a legitimate all-skipped run would read unknown). The only open act is to re-point gripe 17's SORTED tag to `ci-wait-reads-run-status.md:20`. This gives up a guard against GitHub one day reporting an all-skipped run as `success`. No sign of that exists today.
2. Item B probably needs no owner question. The gripe is a consultant relay, not owner-typed, and the plan itself recommends option (a), closing B. The decision record at `lanes-run-no-full-ci-job.md:59` already says the base read is the guard for this exact incident. The consultant can take (a) as its own pick (closing B and filing one note under `docs/notes/`) and name it under Done. Not building is reversible, so the rule `parallelism-keep-going` allows the pick without asking. This gives up the owner's chance to ask for the brief-side guard (option b) up front. He can still reverse the pick.

**Gaps**
- None missing for the group's three gripes. Gripe 17's other cases are already covered on main:
  - the false green on a head with red jobs, by pull request 3815;
  - the single early wake, because draft-era runs no longer settle the wait (`ci-wait-reads-run-status.md:20`).
- Possibly extra: Q1 as an owner question (see route 2).
- Out of scope, not a gap: a no-rollup repo whose draft run has one job that does not skip on drafts would still read green. q_max hit this on 11-14 (runs 43571189286 and 43566183997, job `push-skip`, from its old `checks.yml`). Its current workflows skip every pull-request job on drafts, so the case cannot happen there today.

Files:
- /Users/shivinate/Developer/claude-settings-group-plans/group-4-plan.md
- /Users/shivinate/Developer/claude-settings/hooks/ci_wake.py
- /Users/shivinate/Developer/claude-settings/docs/decisions/ci-wait-reads-run-status.md
- /Users/shivinate/Developer/claude-settings/docs/decisions/lanes-run-no-full-ci-job.md
- /Users/shivinate/Developer/claude-settings/docs/decisions/brief-claim-has-probe.md