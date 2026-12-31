# A late confirm of a queue merge can read the wrong base

- **What.** `confirm_merged` takes the pull request's `merge_commit_sha` as its merge commit, and that commit's first parent as the base before the merge. After pull requests 6110 and 6115 merged by the queue, GitHub's read named commit 31d7bb739c for both. That commit is the merge of pull request 6118, a later pull request. Their own merge commits on main are 5130148603 and 064ccdc0d9. So the base read as 064ccdc0d9, which already held both heads. `git log 064ccdc0d9..<head>` was empty and each confirm printed `pace: unknown` (23:52 UTC Dec 30, 2026). The changed-path read `<base>...<head>` of the same range is empty too, so the after-merge steps that read the changed paths get an empty list with no error. Why GitHub named the later commit is unknown.
- **Where.** `merge/merge_confirm.py` `confirm_merged`. It reads `info["merge_commit"]`, set by `merge/merge_host.py` `Host.info`. A fix: take the merge commit from the base itself. `Host.main_merge_of(base, head)` in `merge/merge_host.py` returns the first-parent merge whose second parent is the head.
- **Decision.** `pace-numbers-reader` (the pace window starts at the first lane commit).
- **Retire.** Not built yet. A case in `merge/test_merge_pace.py`, red first: the host names a later pull request's merge commit, and the confirm still reads the base before this pull request's own merge.

Seen: 2026-12-30 x1
