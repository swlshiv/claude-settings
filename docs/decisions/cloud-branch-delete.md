# A workflow deletes the merged and archived branches the cloud cannot

## The ruling

The cloud relay refuses a branch delete (R45, how cloud sessions delete branches).

- Owner, 2026-11-11 15:19 CST, on option g: "i think my answer is G right". An Actions workflow with GitHub's own token deletes the rest the Oct 30 grant allows.
- Owner, 2026-11-11 15:31 CST, on option k: "sure k is fine". One shared branch-sweep action in claude-settings, called from each repo's existing CI at each push to main, with that repo's own token.
- Owner, 2026-12-23 23:12 CST: "if cloud can't delete branches can they at least well label themselves as like "archive" branches? So that it's a clean sweep and/or github job that can clear them all?"
- Owner, 2026-12-23 23:22 CST: "ya correct we now do derived / shared helpers etc". The keep list has one home, never a second.

## The action

`actions/branch-sweep` is the shared call, and `actions/branch-sweep/sweep.py` holds every rule. `.github/workflows/branch-sweep.yml` is this repo's caller. It runs on a push to `main` and on a manual run.

Deletes are off. The action's `delete` input turns them on. A later pull request turns them on here, after the delete list in a run's log is read. It sets the input and raises the caller's `contents: read` to `contents: write`. No call in another repo is added yet.

## The rules

A branch is deleted only when its tip is on the default branch or on an `archive/*` branch. These stay whatever their tip:

- the default branch, `main`, `stable`, and the record branch of the repo's layout;
- each name in `merge.keepBranches` of `.github/stamp.json`;
- `lease/*`, `gh-readonly-queue/*`, `merge-lock/*` and `archive/*`;
- the head and the base of an open pull request;
- `<slug>` and `lane/<slug>` of a live step lease;
- a branch pushed in the last 24 hours, read from GitHub's push log;
- a name with a character outside letters, digits and `._/-`, or a leading `-`.

A repo with no `.github/stamp.json` keeps no extra name.

A read that fails (config, branches, pull requests, push log, leases) lists and deletes nothing, and says `unknown`. Each delete names the tip it read (`git push --force-with-lease`), so a branch that moved stays.

The run ends green on `unknown` and on a refused delete, with a warning. A red run on `main` stops merges, and the failure leaves only an old branch behind.

## Cost

Per run: one job on each push to `main`, no timer, no file committed, no artifact.

- Requests: one per 100 open pull requests, one per 100 pushes in the last day, one lease listing and one lease fetch, and one per deleted branch.
- Process starts: the sweep, two `gh`, five `git` for the reads, and one `git push` per deleted branch. On GitHub each networked `git` also starts `gh` once for the login.

`lint/test_branch_sweep.py` (`test_many_branches_cost_two_rest_calls`) keeps the `gh` starts from growing with the branches.

Kind: process
Home: actions/branch-sweep/sweep.py
