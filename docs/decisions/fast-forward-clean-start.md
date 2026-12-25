# A session fast-forwards its own clean checkout to origin/main

Question: when may a session move its checkout to origin/main by itself?

## Ruling

Owner, 2026-11-12 21:59 CST: at session start, a session fast-forwards its own clean checkout to origin/main. Owner, 2026-12-24 19:26 CST (waiting-page card 1383, option A): a clean branch with no commits of its own moves too.

## What it does

- When: a `startup` or `resume` start, and a prompt the owner typed. A `compact`, `clear` or `fork` start and a machine prompt move nothing.
- Moves: the default branch, or any branch with no commit that origin/main lacks. A branch stays checked out under its name.
- Holds: a detached HEAD, a commit of its own, an uncommitted or untracked file, an ignored file in the way, a merge, am, rebase, cherry-pick or revert in progress, another live session in the folder, a running agent or background command, an agent's worktree, and any read that cannot answer.
- A move prints one "moved X to Y, N commits" line. At a start, a checkout with no commit of its own that is held says why.

## Cost

No timer, no long-lived process, no file written but git's own. A start runs a python process and reads local git. An owner prompt reads local git, and runs `git fetch` of origin/main when no local hold applies. The time it takes is unmeasured.

## Known gaps

- A Monitor call and a Workflow run are not read as running jobs: `hooks/stall_watch.py` `scan_jobs` does not list them.
- A move at a prompt does not reload `CLAUDE.md` or the hooks of that turn; the line says when `CLAUDE.md` changed.

Kind: process
Home: hooks/clean_forward.py
