# A workflow deletes the merged and archived branches the cloud cannot

## The ruling

The cloud relay refuses a branch delete (ruling r45, how cloud sessions delete branches).

- Owner, 2026-11-11 15:19 CST, on option g: "i think my answer is G right". An Actions workflow with GitHub's own token deletes the rest the Oct 30 grant allows.
- Owner, 2026-11-11 15:31 CST, on option k: "sure k is fine". One shared branch-sweep action in claude-settings, called from each repo's existing CI at each push to main, with that repo's own token.
- Owner, 2026-12-23 23:12 CST, asked that cloud sessions "at least well label themselves as like "archive" branches", so that a sweep or a GitHub job can clear them all.
- Owner, 2026-12-23 23:22 CST: "ya correct we now do derived / shared helpers etc". The keep list has one home, never a second.

## The action

`actions/branch-sweep` is the shared call, and `actions/branch-sweep/sweep.py` holds every rule. `.github/workflows/branch-sweep.yml` is this repo's caller. It runs on a push to `main` and on a manual run.

Deletes are off. The action's `delete` input turns them on. A later pull request turns them on here, after the delete list in a run's log is read. It sets the input and raises the caller's `contents: read` to `contents: write`. No call in another repo is added yet.

For that later pull request: pull requests and leases are read once before the delete loop, so read them again before each delete or in small batches, and measure the push rate limit.

The workflow lint of the old pull request is dropped: the loop is Python, and `lint/test_branch_sweep.py` covers it.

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

A read that fails (config, branches, pull requests, push log, leases) lists and deletes nothing, and says `unknown`. So does a checkout with no full history (a caller that omits `fetch-depth: 0`). Each delete names the tip it read (`git push --force-with-lease`), so a branch that moved stays.

The run ends green on `unknown` and on a refused delete, with a warning. A red run on `main` stops merges, and the failure leaves only an old branch behind.

## Cost

The sweep runs at most once per push to `main` or manual run, with no timer, no committed file and no artifact.

- Requests: at most one REST read per 100 open pull requests and per 100 pushes in the last day, at most one lease listing and one lease fetch, which is retried once when it fails (`FETCH_TRIES` in `hooks/lease.py`), and at most one push per deleted branch.
- Process starts: at most one sweep, two `gh`, seven `git` for the reads (with git 2.41 or later), and one `git push` per deleted branch.
- On GitHub a networked `git` also starts `gh` for the login.

`lint/test_branch_sweep.py` (`test_many_branches_cost_two_rest_calls`) keeps the `gh` starts from growing with the branches.

Kind: process
Home: actions/branch-sweep/sweep.py
