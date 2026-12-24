# A workflow deletes the merged and archived branches the cloud cannot

## The ruling

The cloud relay refuses a branch delete (ruling r45, how cloud sessions delete branches).

- Owner, 2026-11-11 15:19 CST, on option g: "i think my answer is G right". An Actions workflow with GitHub's own token deletes the rest the Oct 30 grant allows.
- Owner, 2026-11-11 15:31 CST, on option k: "sure k is fine". One shared branch-sweep action in claude-settings, called from each repo's existing CI at each push to main, with that repo's own token.
- Owner, 2026-12-23 23:12 CST, asked that cloud sessions "at least well label themselves as like "archive" branches", so that a sweep or a GitHub job can clear them all.
- Owner, 2026-12-23 23:22 CST: "ya correct we now do derived / shared helpers etc". The keep list has one home, never a second.

## The action

`actions/branch-sweep` is the shared call, and `actions/branch-sweep/sweep.py` holds every rule. `.github/workflows/branch-sweep.yml` is this repo's caller. It runs on a push to `main` and on a manual run.

Deletes are on in this repo: the caller sets the action's `delete` input to `true` and grants `contents: write`. The input's own default is off. No call in another repo is added yet.

Deletes go in batches of 50 (`BATCH`), one `git push` each, one `--force-with-lease` per branch, not atomic. Before each batch, the first included, the sweep reads again:

- the heads and bases of the open pull requests;
- the live step leases;
- the live tips of origin's branches (one `git ls-remote`).

It drops from the batch each branch that a pull request or a lease now names, or whose tip is on no live default or `archive/*` tip that the clone holds. So once the default branch moves during a run, a branch merged only into it stays for a later run. The push log is not read again: a later push moves the tip, and the lease keeps the branch.

The loop stops, with a warning, when a re-read fails or when a push gives no answer for a branch (a hang, no start, a remote error). The branches of a hung push are not counted as deleted, though some may be gone.

Measured with git 2.43.0 against a local bare repo (path and `file://`): with a lease on each ref, one ref that moved, is already gone or that a server hook refuses is rejected alone, and the other refs of the push are deleted. A gone ref and a moved tip both read `stale info`, so the sweep reads the live branches again to count a gone one as deleted. GitHub's own answer to a refused ref is unmeasured: the first live run met none.

The first live run on GitHub (branch-sweep run 51658847302, 14:10 to 14:12 CST Dec 24, 2026) deleted 943 of 943 branches in 19 pushes. A push took 5.1 to 6.8 s, and the whole loop 140 s. GitHub refused nothing, so its push rate limit is above that pace and otherwise unknown. Each batch's line in a run's log gives the number deleted and the push's seconds.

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

A read that fails before the list (config, branches, pull requests, push log, leases) lists and deletes nothing, and says `unknown`. So does a checkout with no full history (a caller that omits `fetch-depth: 0`). Each delete names the tip it read (`git push --force-with-lease`), so a branch that moved stays.

The run ends green on `unknown` and on a refused delete, with a warning. A red run on `main` stops merges, and the failure leaves only an old branch behind.

## Cost

The sweep runs at most once per push to `main` or manual run, with no timer, no committed file and no artifact.

- Requests, to list: at most one REST read per 100 open pull requests and per 100 pushes in the last day, and one lease listing and one lease fetch, which is retried once when it fails (the lease helper's `FETCH_TRIES`).
- Requests, per batch: at most one REST read per 100 open pull requests, one lease listing (and a lease fetch only for a record not read before), one branch listing and one push. A push that reports `stale info` adds at most one branch listing.
- Process starts, to list: at most one sweep, two `gh` and seven `git` (with git 2.41 or later). Per batch, at most one `gh` and four `git`, plus the lease fetch's two and the `stale info` listing's one when they happen. No start is per branch.
- On GitHub a networked `git` also starts `gh` for the login.

`lint/test_branch_sweep.py` (`test_many_branches_cost_two_rest_calls`) keeps the `gh` and `git` starts from growing with the branches of a batch.

Kind: process
Home: actions/branch-sweep/sweep.py
