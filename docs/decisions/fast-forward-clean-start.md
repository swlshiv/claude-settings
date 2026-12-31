# A session fast-forwards its own clean checkout to origin/main

Question: when may a session move its checkout to origin/main by itself?

## Ruling

Owner, 2026-11-12 21:59 CST: at session start, a session fast-forwards its own clean checkout to origin/main. Owner, 2026-12-24 19:26 CST (waiting-page card 1383, option A): a clean branch with no commits of its own moves too.

Owner, 2026-12-27 21:06 CST (waiting-page card 1108, option F, "Tell it after 20 merged pull requests"): at a prompt, a lane with its own work is told once when main has merged 20 or more pull requests that it lacks. It moves nothing.

Owner, 2026-12-30 (waiting-page card 1473, option B, "Also say when main now clashes"): that line also says when merging main would clash with the branch.

## The behind-main line

- When: every prompt, an agent notice and a peer's message included. A machine prompt still moves nothing.
- Who: a branch other than `main` with a commit origin/main lacks, or with uncommitted or untracked files.
- Count: the first-parent commits of origin/main that HEAD lacks, as last fetched. Each is one merged pull request where main takes merge or squash commits only; a rebase merge or a direct push counts per commit.
- Once: said again only after the branch takes main in and falls 20 behind anew.
- Clash: a second line says that main now clashes and a main-in is due (decision `merge-needs-current-base`, rule d), when `git merge-tree --write-tree HEAD <fetched main>` finds a conflict. It is read only when the behind-main line is about to print, so a clash that starts later is not said. A clean merge or a failed read adds nothing. Nothing is merged.
- Silent: a detached HEAD, and a clone too shallow to share a commit with origin/main.
- Cost and code: `behind_line` in `hooks/clean_forward.py`, with the `case_behind_line_*` cases in `hooks/test_local_time.py` as proof.

## What it does

- When: a `startup` or `resume` start, and a prompt the owner typed. A `compact`, `clear` or `fork` start and a machine prompt move nothing.
- Target: a start fetches origin/main first. A prompt makes no network call (decision `stale-install-cost`): it moves to the origin/main last fetched.
- Moves: the default branch, or any branch with no commit that origin/main lacks. A branch stays checked out under its name.
- Holds: a detached HEAD, a commit of its own, a commit on the branch's upstream or `origin/<branch>` that origin/main lacks, an uncommitted or untracked file, an ignored file in the way, a merge, am, rebase, cherry-pick or revert in progress, another live session in the folder, a running agent (one that waits on its own background work included), background command, Monitor or Workflow, those launched before a `/clear` included, an agent's worktree, and any read that cannot answer.
- A move prints one "moved X to Y, N commits" line. At a start, a checkout with no commit of its own that is held says why.

## Cost

No timer, no long-lived process. A move writes no file but git's own; the behind-main line writes `<session_id>.behind`, and its `merge-tree` writes objects into the object store. A start runs a python process and reads local git. For a move, an owner prompt starts no git where the files show nothing to move, and reads local git only otherwise. For the behind-main line, every prompt starts no git where the files show HEAD at or on top of origin/main, or where HEAD and the two tips stand as last judged. Otherwise it starts up to 6 git reads. The sixth is the `merge-tree`, when the line is about to print. A branch 20 or more behind with no work of its own pays these reads on each prompt. A checkout that is behind and otherwise free also reads each transcript the session's process wrote. The time it takes is unmeasured.

## Known gaps

- In a partial clone, the `merge-tree` of the behind-main line may fetch the blobs it lacks.
- A prompt reads origin/main, the upstream and `origin/<branch>` as of the last fetch.
- A job launched before a `/clear` is not seen when the session's process has no session record.
- A Monitor or Workflow whose end notice is lost holds the checkout for 24 hours of transcript time.
- A move at a prompt does not reload `CLAUDE.md` or the hooks of that turn; the line says when `CLAUDE.md` changed.

Kind: process
Home: hooks/clean_forward.py
