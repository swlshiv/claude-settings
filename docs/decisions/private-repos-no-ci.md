---
id: pending
slug: private-repos-no-ci
---

# How CI works in a private (paid) repo

## The ruling

This record says how CI works in a private (paid) repo, under the owner's 2026-12-03 ruling, which replaces the Nov 16 and Nov 28 rulings on hosted CI. The title takes its wording from the 14:46 CST words below. Owner ruling, 2026-12-03, word for word:

- 14:34 CST, typed in the OFCI session and relayed by it: "oh tell sim manager this is so stale now why does it still exist"
- 14:39 CST, in Sim Manager's chat: "id say maybe we just delete the ruling?"
- 14:46 CST, in Sim Manager's chat: "okay maybe just entirely restructure the ruling then to no longer say no ci in paid repos and just be instead thhe ruling on how ci works in paid repos?"

Ruling `own-all-jobs-passed-removed` (owner, 2026-11-15 19:08 CST) removed the one status check from the shared form for the other repos. It does not apply to swlshiv/claude-settings `main` (owner, 2026-12-21 19:57 CST). Decision `main-branch-protection` holds the rule for the other repos.

## The value

`merge.requiredChecks` in `.github/stamp.json` takes `"protection"` (the default), `"none"`, `"first-proof"`, or a non-empty list of check names. An empty list stays refused.

- `"none"` names no required check. `required_names` returns an empty list and does not stop.
- `"none"` reads neither the ruleset nor the branch protection. GitHub's own merge call refuses a check that is still required, so that read would only copy a refusal.
- `refuse_pinned_mismatch` compares a pinned list only. It has nothing to compare under `"none"` or `"first-proof"`.
- Under `"none"`, a head with no check and no workflow run reads green. `head_read` returns before it reads a run. Under the other values it reads pending, because GitHub has not made the run yet.
- A setup PR's own head `stamp.json` sets `requiredChecks` and nothing else, and only when the head says `"none"` and the PR changes that field against its merge-base with the base (owner ruling, page item 929 b). Then the PR lints and merges with no flag. `load_config` reads the head's stamp and checks it in full (the deadline too), and takes `requiredChecks` from it. Every other field is the base's: `standingGrant`, `afterMerge`, `ignoreChecks`, `keepBranches`, `readyChecks`, `lintJobs`, `lintSuites`, `deleteBranch`, `method` and `deadlineMinutes`. A stamp missing at the merge-base reads as `"protection"`, so a PR that adds the stamp with `"none"` changes it. A head that says anything else, or a `"none"` the PR left as the base had it, is judged on the base's stamp, so a PR never loosens its own gate. `head_read` reads the head's stamp by the same rule.
- Under `"none"` or `"first-proof"`, a lane PR passes lane lint on its local steps alone. `lane_lint` reads no draft run of `lane-touched-tests`, and a failing local step still fails.
- As merge/merge.py reads it, a stamp that says `"first-proof"` means CI is live on the base, so the head needs a proof (`FIRST_PROOF`, `needs_head_proof`). No code in the tool writes the stamp; a repo's own change moves it from `"none"` to `"first-proof"`. `"first-proof"` is the other pinned string; decision `merge-needs-current-base` says what it does. It is the consultant's pick of 13:58 CST, Nov 24 2026, undoable and not a ruling; the owner may reverse it.

## What still reads red

Under `"none"`, no CI run: the tool reads no workflow run, finished, red or pending, on the head or on main. The one gate under `"none"` is a lane-lint PASS on the live head (owner pick, page item 1025 b, 2026-12-07 20:12 CST): `merge --confirm` calls `lint_check` on a computer too, and `lint_check` reads the head's own check rows once to see whether CI already proved the head. A repo at `"none"` whose workflows still run gets no hold from them. Under `"first-proof"`, a red `ROLLUP_JOB` rollup on the head holds the head (`head_read`).

- Under `"none"`, `head_state` and `head_read` read no check and no run, and return green. Under `"first-proof"`, `head_state` reads none either, unless `confirm` asks for the proof (`needs_proof`, in `head_state`). `confirm` skips the head read under `"none"` only.
- Under `"none"` or `"first-proof"`, `base_state` reads no run of the base, so a red or pending run on main holds no merge.
- Under `"none"`, a run left on the head holds nothing.
- Under `"none"`, a pending required check on the base's branch protection is still GitHub's to refuse. The tool names that cause when GitHub reads the pull request BLOCKED.
- Under `"none"` or `"first-proof"` (`no_ci`, in `confirm`), the tool assumes no check runs on a commit it pushes, so a heal pushes and merges in one run.

## Owner rulings on hosted CI

- Who turns hosted CI on: the owner rules on each private repo before it turns on hosted CI. Owner, 17:04 CST, Dec 3 2026, typed in the Mac lane's chat, answering option 75b ("you rule on each repo"): "yes me". Relayed by mail 57148fbf65b3 to Sim Manager, 17:06 CST.
- What stops hosted CI spend: the org's Actions budget is the one spend stop. There is no per-repo minutes cap. Owner, 17:04 CST, Dec 3 2026, typed in the Mac lane's chat, answering option 76a ("the org budget is the one stop"): "correct". Relayed by mail 57148fbf65b3 to Sim Manager, 17:06 CST.

Kind: build
Plan: docs/decisions/private-repos-no-ci.md#the-value (all)
Home: merge/merge.py
