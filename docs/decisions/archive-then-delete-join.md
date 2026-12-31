# A remote branch delete after its archive push runs only when `&&` joins it

## The ruling

The guard rule in `hooks/guard.py` for a delete after an archive push (its pinned id is the roadmap step's slug, kept in code and tests) refuses a remote branch delete that follows an archive push of the same branch in one command. The delete runs only when `&&` joins every step from the push to the delete. The delete is `git push --delete origin <b>` or `git push origin :<b>`. The archive push is a refspec whose destination is `archive/<name>`.

1. The mistake: in the Degen repo, a loop ran `git push origin "origin/$b:refs/heads/archive/$b" 2>&1 | tail -1; git push origin --delete $b` under zsh, where `$b:r` also expands as a modifier. The `| tail` hid each failed archive push and the `;` ran the delete anyway. Six branches were deleted with no archive copy. They were restored from a local clone, by luck.
2. The harm stopped: a branch deleted on the remote after its archive push failed, which loses it with no copy (rule `shared-trees-archive-then-delete`).
3. Only `&&` ties the delete to the push's exit status. A line break right after `&&` stays in that chain. A `;`, a newline, `||` or a pipe ends or hides that status, and each is refused. A pipe followed by `&&` is refused too, since `&&` then reads the last pipe stage, not the push.
4. A push and a delete pair when they name the same branch by text. `${b}` folds to `$b`, and `$b` pairs with `$b` by equality, with no expansion read.
   - An explicit source names its own branch alone. `origin/<name>` is `<name>`, whatever the archive name is.
   - A `HEAD` or `@` source names no branch. The archive name stands for it, with and without a `-N` suffix.
   - A delete of a branch pairs only with its own archive push, never with the archive push of another branch.
   - An archive push with an empty name (`HEAD:archive/`) pairs with nothing.
   - The shape of a taken name is `ARCHIVE_COPY_SUFFIX`, the one home that `hooks/guard_merge.py` also reads for its copy check.
5. The remedy names `&&`. Retry with the delete joined to the push by `&&` alone.
6. The check runs for POSIX shells only. It reads segments through `split_segments`, so a quoted `;` is text.
7. The same rule refuses a delete that leaves a branch with no copy. For each branch a delete names, it reads the local remote-tracking head, `refs/remotes/<remote>/<name>`. The branch is covered when that head is contained in the remote's default branch or in any `archive/` branch under that remote other than a ref the same command deletes there, since those refs go with the delete (one `git for-each-ref --contains`, every deleted ref filtered from its answer). The command's deletes are read together, per folder and remote, across `&&` and `;` steps. So `--delete archive/A archive/B`, or two deletes joined by `&&`, is refused when A and B share a head that is on no other ref. The reason names both. Deleting A alone, with B kept, is allowed. A delete of the default branch itself is not read here: the force-push rule refuses it. Deleting `archive/Z` is refused when no other ref holds Z's head. The copy check runs for a PowerShell call too, since it needs no `&&`. The default branch is `resolve_default_base`, never a literal `main`. It is also covered when the text of the same command holds an archive push of that branch, ahead of the delete and joined by `&&`. This is needed because the archive's tracking ref does not exist yet. Anything else is refused, and the reason names the uncovered branches only. Incident: a branch was deleted in the same command as an archived one, before its own archive push. The standing grant for branch deletes covers a branch whose last commit is on the default branch or an archive branch.
8. The remedy: push the branch to `archive/<name>` first and join the delete to that push with `&&`. The refusal prints the whole line, with `<name>` as the placeholder: `git fetch origin +<name>:refs/remotes/origin/<name> && git push origin origin/<name>:refs/heads/archive/<name> && git push origin --delete <name>`. The fetch comes first because the push sends the local copy of the branch, and an old copy would leave newer commits out. Or, if it was merged by a merge commit, fetch first. A fetch does not clear a squash-merged head, since that head is on no default branch: the archive-first remedy does.

Named limits (`guard-guards-mistakes-only`):

- `if git push ...; then git push --delete ...; fi`, `set -e`, and `git push ... || exit` already tie the delete to the push and are still refused. One retry with `&&` fixes each.
- One push that carries both refspecs (`git push origin HEAD:archive/x :x`) never pairs. Git sends both refs in one call and the pair is not read. It stays a note.
- `bash -c` bodies, heredocs and script files are not read. PowerShell gets the copy check only, never the `&&` pairing.
- A variable branch name (`$b`) is unreadable as a ref, so its delete allows.
- The `&&` pairing ignores the remote: an archive push to `origin` joined to a delete on `upstream` counts the branch as archived, so the `upstream` delete skips its copy check. The reading of other remotes holds for a lone delete only.
- An unreadable head allows: no local tracking ref, a failed or timed-out git read, or no default branch found. A guard stops mistakes, and a network read (`ls-remote`) on every push can time out.
- X's own head is read from the local tracking ref, which a branch delete does not refresh. A branch another clone advanced reads as its old head, so it can read as covered and be deleted with its newer commits uncopied.
- The local archive refs are as fresh as the last fetch. An archive pushed from another clone since then is not seen, so a delete the remote would cover can be refused until a fetch.
- When `resolve_default_base` falls back to local `main` and `<remote>/main` is absent, the default arm never covers, so a merged branch is refused. The archive-first remedy still works.
- A cloud session cannot delete a remote branch by `git push`: `git push origin --delete` answered "RPC failed; HTTP 403" (measured 22:55 CST Dec 23 2026). Branch `lane/cloud-delete-probe` stays on origin at 28ba29453f; a session on the owner's computer must delete it. Unmeasured: whether a cloud session can delete a branch by any other route.
- Cost: no network, no file written. Per deleted branch, `rev-parse` and `for-each-ref --contains`, at most two local git processes. The default-branch resolver runs once per folder and remote (one `symbolic-ref`, then up to five `rev-parse` with a dangling `origin/HEAD`), not once per branch. A delete of several branches adds one `rev-list -n 1` that asks whether the default branch holds every head, and stops there when it does. A branch with an unreadable head stops after the first.

Risk kind: likely risk. The loop was written in normal work.

Kind: process
Home: rule:shared-trees-archive-then-delete
