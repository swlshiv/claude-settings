# Session setup is one shared command, and each repo builds on it

## The ruling

Owner, 2026-12-22 23:08 CST (relayed): a repo's worktree setup "should've just pointed to claude-settings for this". The design below is the lane's.

Owner, 2026-12-28 11:53 CST, on what a repo may own. He confirmed "A repo has its own hook only as a named exception, for a creation step that .session-setup.json and .worktreeinclude cannot do" with "this is exactly right". At the same time: "anything further that a repo needs on top of it btw, it'd still call in claude-settings as its core reference point so it never goes stale and then atop of it build whatever bespoke shit it must need". So:

- A repo's `WorktreeCreate` entry calls `session-setup create`. A repo's start hook calls `session-setup start`.
- A repo's own steps go in `.session-setup.json`. The git-ignored files it copies go in `.worktreeinclude`.
- A repo adds its own code only for a step those two files cannot do. That code runs after the shared command, never in its place. The repo's record names the step and why the two files cannot do it.
- Repo code that is not setup of a checkout's untracked state, such as a check that a local database runs, is not governed here.

`hooks/session_setup.py` (command `~/.claude/bin/session-setup`) sets up the untracked state of a checkout: packages, a venv, caches, git hooks. A repo names only its own steps, in `.session-setup.json` at its root, and calls the command from its own hooks. A repo with no such file gets no step.

## The checkout kinds

Read in this order:

- `worktree`: the git dir differs from the common git dir. A worktree inside a cloud clone is a worktree.
- `cloud-clone`: `guard_core.is_cloud()` holds.
- `main`: every other checkout. No step runs there and nothing is deleted there, from its root or from a subfolder.

The tree is the top level of the payload's `cwd`, else of `--tree`. With neither, nothing runs. The process's own folder is never used: a desktop worktree session runs its hooks in the main checkout's root.

## The commands

- `start` runs the foreground steps, starts the background steps in one detached runner, and always exits 0. It names each failed step. It reads stdin to its end, so a caller outside a Claude hook passes `</dev/null`.
- `run --wait` runs every step to its end, waits for a runner that is already at work, and exits non-zero when a step fails.
- `create` answers a `WorktreeCreate` hook. With `--base head`, it cuts the branch from HEAD of the payload's checkout; without it, from origin's default branch. It makes `<main>/.claude/worktrees/<name>` on branch `worktree-<name>` with `--no-track`. Under the add lock, it first claims a finished agent's tree that the agent-end reap would remove, and moves that tree to the new path (decision `worktree-reuse`). With no claim, it adds a tree. It reuses a tree or a branch that is there. It copies each file that `.worktreeinclude` lists and git ignores, because a `WorktreeCreate` hook turns off Claude Code's own copy. It skips a listed file at or under a step's `clone` folder. Then it does what `start` does. Stdout holds the path and nothing else. A failed step never fails the creation. The claim and `git worktree add` run under the add lock. It appends one line to the clone's `session-setup/create.log` (decision `worktree-reuse`).
- `report [--tree PATH]` prints the clone's create log per kind: the calls, and the total and mean files for `fresh` and `reused`. With no log it says so. It exits 0.

## The steps file

`{"steps": [...]}`. Each step has a `name`, `kinds` (`worktree`, `cloud-clone`) and `run`, a list of arguments with no shell. The optional fields:

- `done`: a file that says the step is complete. With no `done`, the step runs at every start.
- `input`: a lockfile. The step is complete when `done` holds the sha256 of `input` and a newline. The command writes it after a good run.
- `clone`: a folder to copy from the main checkout in place of the run, copy-on-write only. It needs `input` equal in both trees, a matching `done` in main and no started marker there. The copy goes to a temporary folder in the tree's git dir, `session-setup/<slug>.clone`, then one rename. A rename across volumes falls back to the run. The command removes what is left there at the step's next run, and deletes no folder in the tree.
- `background`: true puts the step in the detached runner.

An unknown field, a wrong type or unreadable JSON runs no step and says so. A `clone` folder that is a link refuses the step (decision `guard-linked-node-modules`). A `clone` folder with no `done` file and no started marker is a person's own install: it counts as complete, with no line printed. `done` and `clone` must be paths that git ignores. When git does not ignore one of them, or tracks it, a step that is owed, or that would count a person's own install, is refused. That step writes nothing in the tree. A `done` equal to `input` makes the steps file invalid, and so do two steps of one kind that name one `clone` folder.

## A killed run

A runner holds an OS file lock in the tree's git dir, and each child inherits it, so a second install never starts while the first one's child lives. The system frees the lock on death. A step writes a started marker there before it runs and clears it only on success, so a marker with a free lock means that the step runs again. Each run stops on a hang, not on total time (decision `hang-stop`). On Windows a child cannot keep the runner's lock, so a killed runner frees it while its child may still run. A step that leaves a daemon running keeps the lock held on macOS and Linux, so later runs find the tree busy.

## What each repo keeps

- The `WorktreeCreate` entry sits in each repo's settings, never in the user settings here: it replaces Claude Code's creation, so one fault in a user-level entry would stop worktrees in every repo. The entry calls the shared `create`, as the ruling says.
- No user-level start entry ships. It would run a repo's commands in a project thread, where Claude Code does not run the repo's own hooks. So a project thread gets no setup from this command. Its environment setup script can call `run --wait --tree <path>`.
- The command is absent in CI, and in a cloud snapshot older than its landing. The caller says so, and a caller of `create` falls back to a plain `git worktree add --no-track`, with no add lock.
- Banchi keeps `scripts/primary_sync.py`: its server calls that sync while it serves.

## Facts

- Claude Code's own worktrees do not fire git `post-checkout`. A plain `git worktree add` does, with the old HEAD all zeros.
- A `WorktreeCreate` hook must print the path, and creation fails if it fails.
- Native settings are not enough: `worktree.symlinkDirectories` links `node_modules`, which `guard-linked-node-modules` forbids.
- Dev-server ports are in `reuse-needs-checkout-proof`.

## The cost

One Python start and a few `git rev-parse` reads for each call. A `create` call also pays for its claim of a finished agent's tree (decision `worktree-reuse`). Each check of a step with no matching `done`, where it names one, adds one `git check-ignore`, and one `git ls-files` with `clone`. With a background step owed, one detached runner that ends with its steps. Files: one lock, one marker and one log per step, in the tree's git dir. No timer. Nothing runs in a repo that does not call it.

Kind: build
Plan: docs/decisions/worktree-setup-is-per-repo.md#the-ruling (all)
Home: hooks/session_setup.py
