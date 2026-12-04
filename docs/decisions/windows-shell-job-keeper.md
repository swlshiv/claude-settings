# On Windows a background call's children end with its shell

## The ruling

Lane pick, step stop-kills-child-tree, 04:36 CST Dec 4, 2026. No rule, money or undo is at stake, so no owner ruling. Decision `stall-watch` holds the stall report, which stays posix. This record holds the Windows half.

TaskStop ends a background Bash's shell and leaves the tree under it (debt `taskstop-leaves-tree`). On Windows the hook gives each background call outside an agent worktree a rewrite, `shell_job_command` in `hooks/stall_watch.py`. It stays unmarked.

- The shell starts the keeper (`hooks/_nowindow.py --shell-job <winpid>`, `keep_shell_job`) as a coprocess, run by the hook's own interpreter (`sys.executable`, as the posix wrapper does), never a bare `python`, which can be the Store alias. The keeper puts the shell, by the Windows pid from `/proc/$$/winpid`, in a new job with no limit (`_new_job_holding`, the one home of making a job, which `put_in_job` also calls), and answers `ready` on its stdout. The original runs after that, in a subshell, as unquoted top-level shell code, so a deny rule still sees it.
- Job membership is the proof of ownership. When the original ends on its own, the shell writes `release` to the keeper's stdin, and the keeper exits and kills nothing: a daemon the original started runs on. A shell that ends with no release was ended from outside, and the keeper calls `TerminateJobObject` on its own job. Each child and grandchild the shell started after `ready` is in that job, so each ends. No kill goes by command text, image name or start time. A keeper that dies kills nothing: the job has no kill-on-close, and the keeper is not in it. The keeper reads the release after the shell's death, so a release written just before a quick exit still counts.
- Git's `bin\bash.exe` is a launcher that starts the real shell as its child. Measured on this PC, 04:55 CST Dec 4: ending the launcher alone leaves the real shell running. The keeper waits on the shell and on that launcher (`_launcher_of`: the shell's parent, only when its image is `bash.exe` or `sh.exe` and it is older than the shell), and ends the job when either ends with no release.
- Fail-safe: if python is missing, the keeper cannot make the job or it does not answer, the original runs unchanged and keeps its return code. The rewrite drops stderr of the handshake and the release.
- The 10 second ready wait (`SHELL_JOB_READY_WAIT`) is a hang guard on the start handshake, not a limit on the command. Decision `hang-stop` ruling R2 reads "no arbitrary time limits, only hangs"; a keeper that never answers is a hang, and the shell stops waiting for it. A miss leaves that call without the kill guarantee: the original runs unchanged, and TaskStop of it leaves its tree.
- Cost: one python process per background call while its shell lives, and one more hook start per background call (the settings row starts python on MINGW only for `run_in_background` true, reading the payload first as the `ci_wake` row does). The keeper takes one process snapshot at its start. The hook starts no child, writes no file and holds no thread. The keeper writes no file and has no thread. `CostTests` in `hooks/test_stall_watch.py` prove the hook's side, and `ShellJob` in `hooks/test_nowindow.py` the keeper's.
- A call from a worktree agent stays unchanged and unmarked on Windows. The harness refuses a wrapped call there on posix; whether it does on Windows is unmeasured. Gap: debt `worktree-bg-unwatched`. A foreground call that its timeout moved to the background, and a PowerShell background call, never reach the hook: debt `taskstop-leaves-tree`.
- Proof: `ShellJob` runs the hook's real output in Git Bash and ends the shell alone. It runs on Windows only and reports SKIP elsewhere, in the Windows step of `checks-windows-rest-3`. `lint/test_hook_platform_exit.py` proves the settings row, and `hooks/test_stall_watch.py` case 5 the rewrite, on every platform. Unmeasured: the real app's TaskStop on this path.

Why: a stopped background run kept writing its log and held its file open for 15 minutes (debt `taskstop-leaves-tree`, 2026-11-30). The shell's end is the one signal the session owns, so the job it joined is the one safe set to end.

Kind: build
Plan: docs/decisions/windows-shell-job-keeper.md#the-ruling (all)
Home: hooks/_nowindow.py
