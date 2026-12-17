# Windows sessions run plain gh

**What.** The gh shim stepped aside on Git Bash, so a Windows session spent the owner's login on every `gh` read. The step-aside is gone, but no Windows run of the shim has been seen: its suite runs the shim cases on POSIX only. Until the owner runs it, a Windows session may still run plain `gh`.

**Where.** `bin/gh` (the PATH walk and the Python hand-off) and `hooks/gh_app.py` (`run_as_owner`, `_sign`, `apps_dir`).

**Decision.** `gh-api-budget` (the gh shim: App tokens for session reads, on the App's own budget).

**Retire.** The owner runs one `gh api` read of a repo that an App lists, from Git Bash on his own PC, and the run shows an App's token went out (the `-i` header block names the App's budget, not the owner's). `lint/test_gh_shim.py::GhRunAsOwner` covers the exit-code route only and already passes, so it does not close this debt. The closing PR cites the owner's run with a `Retire-run:` line.

Seen: 2026-12-17 x1
