---
id: pending
slug: fg-bash-while-bg
---

# A long foreground command waits in the background while the session's agents and background commands run

## The ruling

Owner, 2026-11-16 13:47 CST: "refuse only commands that can run long, such as tests, lint, merges, builds and installs, or anything asking a time limit over 60 s. Quick reads stay in the foreground."

Owner, 2026-11-25 18:33 CST, on option (a), "Exempt merge from the foreground rule": "approved kind of, shouldn't it automatically go to the background in 2 minutes? ORR we spawn a session with the objective of just merging and then ending that session?"

Owner, 2026-12-02 09:17 CST, on question 35 (the tree-switch reason below): "resolve". Both known false alarms were resolved in the design: a new branch with no start point passes, and a run that has ended must not refuse.

Mistake: a session ran a long command in the foreground while its agents and background commands ran. The call held the session still. No notice from that work could be read until the call ended.

Second mistake, 2026-12-01 09:43 CST: a session ran a detached `git checkout` of another pull request's head in its worktree while its own background `merge 4111 --confirm` still ran in that same tree. The merge had landed at 09:40:12, so nothing broke. A background run that reads or writes its tree (a test suite, a ready pass, a merge confirm) would have seen its files change mid-run, and given a verdict, or pushed, for a tree nobody asked about.

Third mistake, 2026-12-22 22:28 CST: a session ran `merge 5418 --confirm` in the background, then ran `bin/item-search --prior-work` in the foreground with no pipe, to brief a builder. The call carried `timeout: 300000`. The timeout clause refused it: a foreground call with a timeout over FG_LIMIT_MS (60 s) can run long, under background work (`fg_long_hit` in `hooks/guard_stream.py`, FG_LIMIT_MS at line 1787, owner, 2026-11-16 13:47 CST). `bin/item-search` is in no long-command list. The same search run in the foreground with no timeout took 24 s and passed. So there was no deadlock. The timeout clause refused the call, and the remedy text (`hooks/guard_stream.py` line 2259) named only `run_in_background`. It did not name dropping the timeout to 60 s or less. The session took the background route. A background run backs nothing for the spawn check (decision `spawn-searches-existing-builds`; `BACKGROUND_GAP` in `lint/search_claims.py`, lines 1059-1060). So the session could not brief a builder until the merge ended. Harm: a lane with long background work (CI waits, merges) cannot start a builder until that work ends. The owner's q_max feedback item 13 (Dec 21, 2026, per the brief) framed this as a deadlock. That framing is not borne out here. Its words are in no record this session could search (unchecked).
- Open, not built: the refusal's remedy should also name "or drop the timeout to 60 s or less". A builder fixes the text on this branch. No other fix is ruled.

## Answer to the owner's question

- The harness moves a foreground Bash call to the background at its 120 s timeout (`docs/debts/notes.md`, entry `timeout-moved-server-unchecked`).
- The merge deadline is 45 min by default (`merge/merge.py:2760`). This repo's stamp sets 80 (`.github/stamp.json:7`). The tool reads that stamp by default (`merge/merge.py:2241`).
- A session that only merges is not built.

## The rule

- The guard rule `fg-bash-while-bg` in `hooks/guard_stream.py` refuses a Bash or PowerShell call that is in the foreground, can run long, and is made while this session has background work. A short merge tool call is exempt (below).
- Refusal text: "refused in the foreground while background work runs"; rerun it with `run_in_background` and it is allowed.
- Background work is a background command or a background agent with no terminal task notice and no TaskStop result. `scan_jobs` in `hooks/stall_watch.py` reads it from the transcript. It is the one reader of that state.
- One lone `mail wait` command is no background work (`LONE_MAIL_WAIT` in `hooks/guard_stream.py`). The whole command is one `mail wait` call with its plain options (`--also`, `--interval`, `--max-seconds`): no pipe, chain, redirect, substitution or second line. Why: the waiter wakes an idle session, a session inside a call is not idle, and a cloud session must keep it running, so the rule refused long calls nearly always. A mail that arrives during a long foreground call is read when that call ends, at most 10 minutes later. Both callers of `background_work_running` read it this way.
- A call can run long when one command in it is a test run (pytest, unittest, jest, vitest, a `test_*` script), a lint, a `merge` run that is not a short merge tool call (below), a build (make, xcodebuild, cargo, go, gradle, a package script named build), an install (pip, npm, brew, apt), or a `verdict` run. A `timeout` over 60000 ms counts too, even on a quick read. The roster is `FG_PROGRAMS` and its neighbours in `hooks/guard_stream.py`.
- A call is read by command word and shape, never by substring. `git status`, `cat`, `grep` and `ls` stay in the foreground.
- A heredoc body is read one body at a time: a body that only feeds data or a script interpreter is not a command, and a body a shell runs stays in view. One miss is accepted: `node - <<E` whose own code line is `npm test`, passed to `execSync`, passes.
- A call that sets `run_in_background`, a call from an agent, and a call made when the transcript is missing or unreadable all pass. A missing transcript fails open, as the question box does.
- The rule judges the PowerShell tool the same as Bash.
- Order: it runs before `check-timeout` (`background-check-through-verdict`). A foreground `merge --lane-lint` under background work gets this refusal. Its rerun in the background then meets `check-timeout`, which refuses any `timeout` on a lane lint (decision `background-check-through-verdict`), so the rerun goes with no `timeout`. With no background work, `check-timeout` refuses a `timeout` on a lane lint too.

## The merge exemption

- A short merge tool call passes in the foreground under background work. The calls are `merge N --ready` and `merge N --confirm`, with `-C PATH` or `--repo-dir PATH`, `--session NAME` and `--head SHA`, in any order.
- The call needs a PR number. A value flag with no value, or a value that starts with `-`, is refused.
- Other bare words pass as values split off a substitution, such as `$(git rev-parse HEAD)`. The PR number is still required.
- `--lane-lint` stays refused in the foreground under background work. So does any other option, such as `--reviewed`.
- A long command inside an exempt call is still judged. `_fg_merge_inner_hit` reads each substitution and backtick part. A nesting too deep to read is refused.
- `_fg_merge_exempt` in `hooks/guard_stream.py` reads the call. `guard_merge` says which segment runs the merge tool. The option names come from `hooks/merge_options.py`.

Cost: no new process and no file written. A call that cannot run long reads nothing. A call that can run long reads the transcript once (unmeasured), by `scan_jobs`, in the guard hook already running, with one timestamp search per line, which reads each job's command (unmeasured). The exemption parses the call's words in that same hook. It starts no process and writes no file. Its cost is unmeasured.

Why: a long foreground wait hides the agents and background commands that are still working. A quick read hides nothing, so it stays.

Why the exemption: a short merge call is the merge tool's own step. Under the rule, a foreground merge under background work was refused. `merge-confirm-repo` records that the auto-mode classifier refuses the background form (measured 2026-11-03 16:56 CST). The exemption removes the first refusal.

## The tree-switch reason

- `shell_hit` in `hooks/guard_stream.py` is a second reason under this rule. It denies a `git checkout`, `git switch` or `git reset` that moves HEAD or rewrites the tree of a checkout where this session's own long background shell command still runs. `run_in_background` on the switch does not exempt it. A call from an agent, a call with no transcript and a failed read allow.
- Refused forms: a checkout or switch to a branch, `main` or a sha, including `--detach <rev>`; a new branch from any start point other than HEAD or `@` (`checkout -b new origin/x`, `switch -c new <sha>`); `switch --orphan`; a reset to a revision with no path, mixed or soft (`reset HEAD~1`, `reset --soft HEAD~1`, `reset main`); `reset --hard`, `--merge` and `--keep`; a switch to a dotted branch name (`switch release-1.2`: `git switch` has no path mode, so the word is a branch). `checkout release-1.2` stays a path. Rule `shared-tree` refuses `--hard` and `--keep` resets first.
- Passes: reads; a path operation (rule `shared-tree` judges those); a new branch with no start point or with HEAD or `@` (`checkout -b new`, `switch -c new`, `-B`, `-C`); `checkout --orphan new` (it keeps the files); `--detach` with no target; a reset that names a path, which changes only the index (`reset src`, `reset HEAD~1 file.txt`, `reset -- file`, `reset -p`); a reset to HEAD; the same call in another checkout; a call after the run's completion notice or a TaskStop. The checkout and switch parse is `parse_head_move` in `hooks/guard_pointer.py`, shared with `head_move_target` (rule `pointer-head`, unchanged).
- A long command is one of `fg_long_segment`'s long forms, read with the short-merge exemption off (`merge_exempt=False`): a background merge run is as long as its checks take. `sleep`, `mail wait` and background agents do not count. The run's folder is read from its command by `_run_dir` in `hooks/guard_core.py`, from the starting call's `cwd` (a `cd T && verdict merge ...` launched from S runs in T, a `git -C` counts too). It is compared with the moved checkout by `.git` stat.
- Liveness, `job_running` in `hooks/stall_watch.py`, used by this reason only. A job counts as running only if its output file exists, its last 64 bytes hold no `[exited with code N]` or `[killed]` end line, and it started less than 24 h before the transcript's newest record time (never the wall clock). A job with no readable time or no output path is not shown to be running. A file that exists but cannot be read counts as running. Measured: the end line lands 0 to 0.36 s after the notice in 1,486 of 1,488 jobs, so the end-line read rarely changes a verdict. The false alarm it fixes is a lost notice: four shell jobs stayed open 43 to 48 days with their output files gone, and TaskStop cannot clear them.
- The foreground reason (`background_work_running`) is unchanged. It has the same lost-notice false alarm. The owner has not ruled on it.
- Remedy text names no target: wait for its completion notice or TaskStop it; to read another revision use `git show <rev>:<path>`, or use your own worktree.

Cost of the tree-switch reason: no process start. A call that names no checkout, switch or reset reads nothing. A matching call reads the transcript in a single line-filtered pass (as the foreground reason does) plus a timestamp pattern search per line, then makes at most a stat and a 64-byte read per open long job in the same checkout. A lone `reset` word that is no path is read as a revision when it is shaped like one (`HEAD~1`, a hex sha) or names a branch, tag or remote-tracking branch, by stat and a read of `packed-refs`, unmeasured. Nothing is written. These costs are not pinned by a test.

Kind: process
Home: hooks/guard_stream.py
Home: hooks/stall_watch.py
Home: hooks/merge_options.py
