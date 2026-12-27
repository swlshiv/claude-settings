# Lane `lane/ci-watch-follows-cd`: the CI watcher reads the repo that the call runs in

Read briefs/common.md first. Files: hooks/ci_wake.py and hooks/test_ci_wake.py. Base: origin/main (it holds PR 5788, which changed this file on Dec 24).

**The mistake.** A session whose own folder is no repository (`/home/user` in a cloud session) runs `cd <clone> && merge 220 --ready`, or the same with `--confirm`. The watcher reads `{owner}/{repo}` from the session's folder. The session is then woken with `CI unknown ... unable to expand placeholder in path: failed to run git: fatal: not a git repository`, and the run's verdict never comes. Seen four times on Dec 24 between 22:27 and 22:32 CST (mail 93e6d5b0bfdb). When the session's folder is another repository, the harm is worse: the watcher reads the same number there and reports the wrong pull request.

**Where it is, on origin/main.**
- `merge_ready_calls` takes the folder from `-C` or `--repo-dir`, else `cwd`. It does not follow a `cd` ahead of the call.
- `merge_calls` gives numbers only, and `main` starts `watch_merge(number, "", cwd, ...)`: a `merge -C <dir> <N> --confirm` ignores its own `-C` too.
- `triggers` gives `(selector, repo)`, and `main` uses `cwd` for `gh pr ready <N>` with no `-R`, after a `cd` too.
- `draft_calls` and `background_pushes` already follow the folder of a push (`push_target`). Their form is the model.

**What to build.**
1. One reader of the folder that a command of the line runs in, used by all three. guard_core has the walk of a shell's folder (`dir_before_segment`, one call per segment that is asked, never one per segment of the line: a long line must stay linear). A `-C` or `--repo-dir` value is relative to that folder, not to `cwd`.
2. When the folder cannot be told (an unread variable, a `cd` that may not have run, a folder that does not exist), the watcher keeps today's folder. It never guesses another repository. A `cd` inside `( ... )`, in a pipe, or after the call moves nothing.
3. Two merge calls for one number in two folders are two watches. Today the number alone is the key. The lock that stops a second watch of the same PR must still tell two repositories apart: read how `lock_pr` and `lock_key` name it, and fix it there if two repos share a key.
4. `-R` or `GH_REPO` still wins over the folder for a `gh` call.
5. The module docstring says which folder is read, in one sentence. No history.

**Cases to show red, by name:** `cd <repo> && merge N --ready`; the same through `verdict`; `cd <repo> && merge N --confirm`; `merge -C <repo> N --confirm`; `cd <repo> && gh pr ready N`; `cd a && merge 5 --ready; cd b && merge 5 --ready`; a relative `-C` after a `cd`. Controls that must stay green: no `cd`; a `cd` after the call; a `cd` in a subshell; `cd "$X"` with an unset X (today's folder); a quoted `cd`; a heredoc that holds the text.

A test drives the hook the way the suite already does (fake gh), and asserts the folder that gh ran in. No network, no real repository.

Cost: the hook runs after each shell call. A command with none of the words that start a watch must import nothing more than today.
