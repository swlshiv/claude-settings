# Windows sessions run plain gh

**What.** The gh shim stepped aside on Git Bash, so a Windows session spent the owner's login on every `gh` read. The step-aside is gone, but no Windows run of the shim has been seen: its suite runs the shim cases on POSIX only. Until the owner runs it, a Windows session may still run plain `gh`.

**Where.** `bin/gh` (the PATH walk and the Python hand-off) and `hooks/gh_app.py` (`run_as_owner`, `_sign`, `apps_dir`).

**Tests.** Landed. Each has a red run on the old code `e2ed86b4b2` (a 2026-12-17 merge): (1) MINGW `uname` rows in the READ and refused-read cases; (2) `GhRunAsOwner` per-platform arms (POSIX `os.execv`, nt `SystemExit`); (3) `MSYS2_ARG_CONV_EXCL=/repos/` set before Python starts; (4) step-aside token cases with `CLAUDE_GH_SESSION_LOGIN` set and unset (this also changes POSIX behaviour, which identity a call uses, and a green Linux run proves only its fixtures); (5) `apps_dir` reads `HOME` first. These tests do not retire this debt. It retires only when the owner runs the shim once in his own Git Bash terminal on Windows (his probe).

**Decision.** `gh-api-budget` (the gh shim: App tokens for session reads, on the App's own budget).

**Retire.** The owner runs one `gh api` read of a repo that an App lists, from Git Bash on his own PC, and the run shows an App's token went out (the `-i` header block names the App's budget, not the owner's). `lint/test_gh_shim.py::GhRunAsOwner` runs both platform arms on any host and already passes, so it does not close this debt. The closing PR cites the owner's run with a `Retire-run:` line.

Seen: 2026-12-17 x1
