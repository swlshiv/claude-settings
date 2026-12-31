# A pull request closes unmerged only with a reason line

## The ruling

Owner, 13:59 CST Dec 26, 2026 (waiting page card 1347): "Sounds like a gap mechanically first. I want this rightened first before we clean the past". The gap: of 57 pull requests closed unmerged since Dec 21, 21 held a readable reason line, 21 gave the reason in other words and 15 gave none (step `pr-close-needs-reason`). Old closed pull requests stay as they are.

The guard rule `pr-close-needs-reason` (`hooks/guard_pr_close.py`) refuses a session's close of a pull request unless a reason line the tools can read exists. The forms are `STATUS_POINTERS` in `merge/merge.py`: replaced by, merged in, or dead end with its reason. The printed placeholder `<why>` is no reason. A close passes when either holds:

- The call's own `--comment` text holds a readable line.
- The newest status line in the pull request's comments is readable, as `sort_status_pointer` reads it.

A comment list that cannot be read, a pull request number that cannot be read, or a merge tool that cannot load, refuses the close as unknown. A GraphQL close names no number, so it is always refused. The pull request body is not read, because the tools read comments only.

It covers `gh pr close`, `gh issue close` on a pull request, the REST and GraphQL forms of `gh api`, and the GitHub connector's two close tools. The merge tool posts its own line before it closes.

**A branch delete is a close.** GitHub closes an open pull request when its head or base branch is deleted. So a push that deletes a branch of a GitHub repo, and a `gh api` DELETE of its ref, need the reason line of each open pull request on that branch. A delete has no `--comment`, so the line must already be a comment. The guard refuses on a variable branch, a delete that `xargs` runs, an unread remote or a failed list read. Only a github.com remote, an ssh alias with `github` in it, or the cloud proxy is judged. A GraphQL `deleteRef` is always refused (step `pr-close-branch-delete`).

**Picked by the lane, with no new verb.** A plan proposed `merge N --close`. A refuter showed that the guard alone reaches the same outcome, with one reader of the forms and no second close route.

**Not covered.** A mirror or prune push, an `xargs` push whose appended words are `:branch` with no delete flag, another URL shorthand for GitHub, a branch rename, a delete in a fork of the head of a pull request into another repo, the GitHub web page and app, `curl` or a script that calls GitHub itself, a workflow's own token, a connector under another server name, a state, query or input file the guard cannot read, an `--input -` body, a GraphQL query from a substitution, a repo from a substitution inside a REST route, a close inside a PowerShell `if { }` block, and whether the reason is true.

Risk kind: seen (the counts above).

Cost: a substring test on each shell call. Only a close loads the merge tool. It reads GitHub only when the call's own comment names no reason: the comment pages, the issue for an `issues` form, and the number of a branch selector. A remote branch delete also reads the remote's URL, the open pull request list and the comments of the pull requests it closes. No file is written beyond the guard's log, and no timer or process is kept.

Kind: process
Home: hooks/guard_pr_close.py
