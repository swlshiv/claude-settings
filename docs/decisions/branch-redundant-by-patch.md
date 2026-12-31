# A branch is redundant by patch, not by ancestry

## The ruling

The sweep (`janitor-one-machine-wide-sweep`, the janitor is one machine-wide sweep) reaps a local branch when the branch is an ancestor of the base, or when `git cherry <base> <branch>` prints no `+`. It names the branch the only copy when a `+` survives and no remote ref contains it, and keeps it unless "An only-copy branch with no worktree" moves it to an archive.

Why: `git merge-base --is-ancestor` reads commit ids, and a rebase writes new ids for the same patch, so a test of ancestry keeps work that nobody can lose. `git cherry` compares patch ids. The direction is safe: an altered commit prints `+` and is kept, and a false `-` needs two identical patches, so the content already sits on the base.

Limit: a squash merge writes one new patch id, so `git cherry` still prints `+`. The known fix runs `git cherry` against a synthetic commit from `git commit-tree <tree> -p <base>`. The sweep does not ship it, because no branch of that shape exists to prove it.

## An only-copy branch with no worktree

The sweep pushes such a branch to `archive/<branch>` on its origin, reads the ref back, and only then deletes it, with its tombstone and restore log line. This rests on the rule `shared-trees-archive-then-delete` and on the owner's words of 14:45 CST Dec 23 2026, "mechanize the rule in code then so that it's not just prose?". It does not rest on his acceptance of 2026-11-29, which speaks of worktrees.

It is on by default. The daily job already installed on a machine runs a fixed `sweep.py --confirm`, and loading a changed job is a separate act. So the default itself switches it on. `--no-archive-branches` turns it off. Previewed first, 2026-12-25 07:11 CST, over the 19 repositories the daily job covers: 101 branches in six of them would go, each through the secret checks. The banchi and mailaudit branches were not read for personal data, and the owner was told so at 09:36 CST; decision `public-paths-no-scrub` holds back only secrets.

A full run with no deadline only: not `--session-end`, `--fast`, `--branches` or `--tier1`. A preview judges, scans and prints, and pushes nothing.

A branch stays `only-copy: <why>` when any of these holds:

- It is under `archive/`, or it is the default branch.
- Its repository has `noArchive`. The primary checkout or the branch's tip commit holds `.no-archive`.
- A stopped rebase or bisect holds it. Such a branch also stays on the path that deletes a redundant one, with or without the flag.
- Its name holds a token shape. The report prints no such shape.
- It is idle under 24 hours by the modified time of its reflog file. This holds with `--attended` too. An empty log counts by its time. A branch with no log is kept. `git gc` resets this clock, so a branch may stay up to 24 hours longer.
- Origin is missing or cannot be read, or lists a branch of its name, or lists its upstream (the default branch aside).
- A commit that origin lacks fails the secret checks of `when-a-worktree-may-be-removed`, "Unpushed commits".
- The push or the read-back fails (`_push_archive`, the same home). A push that gets no answer stops the other pushes in that repository for the run.
- The branch is no longer at the pushed commit just before the delete. A change between that read and the delete is not seen.

At most 50 branches are archived in one repository in one run (`ARCHIVE_BRANCH_CAP`), longest idle first; the report counts the rest and those the secret checks kept. The 24 hours and the 50 are lane picks. A secret that the checks miss goes to origin.

Cost, per full run that archives: at most one `ls-remote` for each repository with a candidate. For each branch the checks reach: a few local reads, one `ls-tree` and at most three `git log` runs. For each archived branch: the push, its read-back and the cut. The time of the scan and of the push is unmeasured.

Checked by `ArchiveOnlyCopyBranchTests` in `janitor/test_sweep.py`.

Protected by the rebase-ghost fixture in `janitor/test_sweep.py`, which goes red against a sweep that tests ancestry alone.

Kind: process
Home: janitor/sweep.py
