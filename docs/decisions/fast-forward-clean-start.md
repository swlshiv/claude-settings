# A session fast-forwards its own clean checkout to origin/main

Question: when may a session move its checkout to origin/main by itself?

## Ruling

Owner, 2026-11-12 21:59 CST: at session start, a session fast-forwards its own clean checkout to origin/main. Owner, 2026-12-24 19:26 CST (waiting-page card 1383, option A): a clean branch with no commits of its own moves too.

## What it does

- When: a `startup` or `resume` start, and a prompt the owner typed. A `compact`, `clear` or `fork` start and a machine prompt move nothing.
- Target: a start fetches origin/main first. A prompt makes no network call (decision `stale-install-cost`): it moves to the origin/main last fetched.
- Moves: the default branch, or any branch with no commit that origin/main lacks. A branch stays checked out under its name.
- Holds: a detached HEAD, a commit of its own, a commit on the branch's upstream or `origin/<branch>` that origin/main lacks, an uncommitted or untracked file, an ignored file in the way, a merge, am, rebase, cherry-pick or revert in progress, another live session in the folder, a running agent (one that waits on its own background work included), background command, Monitor or Workflow, those launched before a `/clear` included, an agent's worktree, and any read that cannot answer.
- A move prints one "moved X to Y, N commits" line. At a start, a checkout with no commit of its own that is held says why.

## Cost

No timer, no long-lived process, no file written but git's own. A start runs a python process and reads local git. An owner prompt starts no git where the files show nothing to move, and reads local git only otherwise. A checkout that is behind and otherwise free also reads each transcript the session's process wrote. The time it takes is unmeasured.

## Known gaps

- A prompt reads origin/main, the upstream and `origin/<branch>` as of the last fetch.
- A job launched before a `/clear` is not seen when the session's process has no session record.
- A Monitor or Workflow whose end notice is lost holds the checkout for 24 hours of transcript time.
- A move at a prompt does not reload `CLAUDE.md` or the hooks of that turn; the line says when `CLAUDE.md` changed.

Kind: process
Home: hooks/clean_forward.py
