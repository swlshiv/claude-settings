---
id: pending
slug: private-repos-no-ci
---

# How CI works in a private (paid) repo

## The ruling

This record says how CI works in a private (paid) repo. It replaces the Nov 16 and Nov 28 rulings on hosted CI, which barred CI in paid repos except degen's pilot (owner, 2026-11-28 16:18 CST: degen goes first). The owner's 2026-12-03 14:46 CST restructure set this scope.

- owner, 2026-11-15 19:08 CST: removed the one status check from the shared form for the other repos (ruling `own-all-jobs-passed-removed`). The exception for swlshiv/claude-settings `main` is in decision `main-branch-protection`.

## The value

`merge.requiredChecks` in `.github/stamp.json` takes `"protection"` (the default), `"none"`, `"first-proof"`, or a non-empty list of check names. An empty list stays refused.

- `"none"` names no required check. `required_names` returns an empty list and does not stop.
- `"none"` reads neither the ruleset nor the branch protection. GitHub's own merge call refuses a check that is still required, so that read would only copy a refusal.
- `refuse_pinned_mismatch` compares a pinned list only. It has nothing to compare under `"none"` or `"first-proof"`.
- Under `"none"`, a head with no check and no workflow run reads green. `head_read` returns before it reads a run. Under the other values it reads pending, because GitHub has not made the run yet.
- From a setup PR's own head `stamp.json`, the tool takes `requiredChecks` and nothing else. It does so only when the head says `"none"` and the PR changes that field against its merge-base with the base (owner ruling, page item 929 b). Then the PR lints and merges with no flag. `load_config` reads the head's stamp and checks it in full (the deadline too), and takes `requiredChecks` from it. Every other field is the base's: `standingGrant`, `afterMerge`, `ignoreChecks`, `keepBranches`, `readyChecks`, `lintJobs`, `lintSuites`, `deleteBranch`, `method` and `deadlineMinutes`. A stamp missing at the merge-base reads as `"protection"`, so a PR that adds the stamp with `"none"` changes it. The base's stamp judges a head that says anything else. It also judges a `"none"` that the PR left as the base had it. So a PR never loosens its own gate. `head_read` reads the head's stamp by the same rule.
- Under `"none"` or `"first-proof"`, a lane PR passes lane lint on its local steps alone. `lane_lint` reads no draft run of `lane-touched-tests`, and a failing local step still fails.
- As merge/merge.py reads it, a stamp that says `"first-proof"` means CI is live on the base, so the head needs a proof (`FIRST_PROOF`, `needs_head_proof`). No code in the tool writes the stamp; a repo's own change moves it from `"none"` to `"first-proof"`. `"first-proof"` is the other pinned string; decision `merge-needs-current-base` says what it does. It is the consultant's pick of 13:58 CST, Nov 24 2026, undoable and not a ruling; the owner may reverse it.

## What still reads red

Under `"none"`, no CI run: the tool reads no workflow run, finished, red or pending, on the head or on main. The one gate under `"none"` is a lane-lint PASS on the live head (owner pick, page item 1025 b, 2026-12-07 20:12 CST): `merge --confirm` calls `lint_check` on a computer too, and `lint_check` reads the head's own check rows once to see whether CI already proved the head. A repo at `"none"` whose workflows still run gets no hold from them. Under `"first-proof"`, a red `ROLLUP_JOB` rollup on the head holds the head (`head_read`).

What that PASS covers, where the base declares `merge.readyChecks` (rulings above unchanged: one gate, and `--confirm` runs no test):

- On a pull request that is no draft, `merge --lane-lint <pr>` runs those rows in the lint tree after a lint pass (`run_lint_ready_checks`, merge/merge_lane_lint.py), and its PASS ends with `Ready checks: PASS`. A FAIL or an unknown posts no PASS, and `--lint-unknown-ok` does not lift it. A row that the lint run printed as PASS does not run again.
- On a draft the lane lint runs no ready row. It says that the rows are owed, and its PASS has no such line. So in the normal flow the rows run once, at the ready step, and again only for a commit pushed after the ready mark.
- The ready step (`merge <pr> --ready`) posts the PASS with the line for the live head once every row passed (`add_ready_line`, merge/merge_ready_pass.py), and only when a lane-lint PASS names that head or carries to it (`lint_carried`). A carried post names the linted head. With no such PASS it posts nothing and names the lane lint. A failed post leaves the pull request a draft.
- A PASS without that line counts for no reader: the join, a carried head, a replaced source, `merge --reviewed` and `--audit-prs` (`counted_lints`, merge/merge_review_read.py). On a draft, `--reviewed` and `--audit-prs` read it as `ready rows owed`, and a reviewed draft with it still joins a ready batch. So, one time, each PASS comment already open on a ready pull request in such a repo stops counting, and that pull request lints again.
- `merge <pr> --ready` on a draft head with no such PASS (none, or FAIL) stops before the first row and names the lane lint. A read of the PASS that failed is not that: every row runs, and a line says the read failed.
- `merge <pr> --ready` on a head with a PASS that holds the line runs only the rows that read the pull request's body (`DRAFT_READY_NOT_READ`), on any base.
- Cost: one run of the ready rows for each head that goes ready, and one for each head linted after its ready mark (q_max, degen and ios-adblock; not pinned). In q_max the rows took 197 to 227 s with no test step and 964 to 1,055 s with it, on two changes that touch many tests. A lane lint alone took 101 to 117 s (q_max's own logs, Dec 25, 2026). A normal app change is unmeasured.
- Given up: on the default base the ready step tests the head's own tree, while the lint of an older branch tests its merge with main.
- Mistake it guards: a commit after the ready mark, a pull request opened as not a draft, or a ready mark set by hand merges with no test. Source: compassdc/q_max#39, Dec 25 2026.
- Limit: the PASS names no rows. A ready row added to the base after the lint, with the head unchanged, reads as passed at `--ready`, and the join takes the same PASS. Scope may skip a row in the run behind the line. That row prints `pass` at `--ready` too, and is not counted as skipped.

- Under `"none"`, `head_state` and `head_read` read no check and no run, and return green. Under `"first-proof"`, `head_state` reads none either, unless `confirm`, the preview or the ready pass asks for the proof (`needs_proof`, in `head_state`). `confirm` skips the head read under `"none"` only.
- Under `"none"` or `"first-proof"`, `base_state` reads no run of the base, so a red or pending run on main holds no merge.
- Under `"none"`, a run left on the head holds nothing.
- Under `"none"`, a pending required check on the base's branch protection is still GitHub's to refuse. The tool names that cause when GitHub reads the pull request BLOCKED.
- Under `"none"` or `"first-proof"` (`no_ci`, in `confirm`), the tool assumes no check runs on a commit it pushes, so a heal pushes and merges in one run.

## Owner rulings on hosted CI

- owner, 2026-12-03 17:04 CST: the owner rules on each private repo before it turns on hosted CI. Typed in the Mac lane's chat, answering option 75b ("you rule on each repo"): "yes me". Relayed by mail 57148fbf65b3 to Sim Manager, 17:06 CST. It stands for each private repo not yet brought to compliance. A compliant repo has the 2026-12-21 21:18 CST ruling below, and the owner hears of it first (2026-12-24 13:51 CST, below).
- owner, 2026-12-21 21:18 CST: a private repo brought to compliance may run hosted CI. The owner's grant, word for word: "private repos that are since brought to compliance cna now run ci". The bulk turn-off was because private repos were and still are not all optimized. The grant covers no repo not yet in compliance. What "brought to compliance" means: the 2026-12-22 23:34 CST ruling below.
- owner, 2026-12-22 23:34 CST, on what "brought to compliance" means, word for word: "They're in full alignment with claude-settings and pass a strict run of compliance-check and ci-hygiene". owner, 2026-12-23 00:43 CST, on what a strict run is, word for word (waiting-page item 1286): "ah i see they dont block then but that's after a strict like named exception items". What a strict run checks, and what it may excuse, is decision `strict-run`. Its picks are the session's, not his.
- owner, 2026-12-24 13:51 CST, typed in the compliance session's chat, word for word: "gotcha, once a repo is fully in compliance with ci-hygiene and ocmpliance check even if private im open to reenabling CI for it so lemme knowon that vein. Just stick to ios-adblock, home, and degen largely". So the session that brings a private repo to compliance tells him when the repo passes both checks. Waiting for his answer before CI goes on is the session's reading, not his ruling. The compliance session works mostly on ios-adblock, home and degen, and on mailaudit: "oh i forgot have mailaudit be in your purview too" (13:58 CST the same day). Joyous left that session's work at 13:50 CST: "you can leave joyous out of ur purview (any work done so far is good to land tho)".
- owner, 2026-12-27 13:56 CST, typed in the cloud session's chat, word for word: "Do not turn CI on in home, degen or ios-adblock before that repo passes a strict compliance run and I say yes."
- owner, 2026-12-03 17:04 CST: the org's Actions budget is the one spend stop, and there is no per-repo minutes cap. Confirmed in the Mac lane's chat, answering option 76a. Relayed by mail 57148fbf65b3 to Sim Manager, 17:06 CST. Still in force under the 2026-12-21 21:18 CST ruling.

Kind: build
Plan: docs/decisions/private-repos-no-ci.md#the-value (all)
Home: merge/merge.py
