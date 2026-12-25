# install.sh is the one installer on every platform

## The ruling

owner, 2026-12-15 11:12 CST: install.sh is the one installer on every platform: Mac, Linux, cloud and Windows, with no post-merge hook. On Windows, a thin install.ps1 only starts install.sh under Git Bash.

owner, 2026-12-15 12:10 CST: the speed-up lands first. install.sh swaps its per-file program starts for shell built-ins before any other step in Migration.

owner, 2026-12-18 10:53 CST: "this", on option b: "Delete now. Gain: dead code gone today. Lose: PR 4847 needs a conflict fix, and its edits to that body are dropped."

## Why

- The old reason is fixed. install.sh landed the POSIX rm shim on Windows. It now skips `bin/rm` on Windows (step 2b), as the old install.ps1 did (rm-path-wrapper, the rm shim decision). On Windows, the destructive-delete guard holds the line.
- One installer keeps one set of steps right. Both files hold 24 of the same steps, and 11 of those differ (see Measured).

## Windows update path

Still true after the move:

- Existing files in `~/.claude` update through the pin link.
- New files appear only after an install run, or a manual one.
- The SessionStart refresh in `settings.json` runs on Windows too, in Git Bash. It fast-forwards local main to origin/main. Then, when the pin is not at origin's stable branch, or at the ref `CLAUDE_SETTINGS_REF` names, it runs `merge/install_from_main.sh` (settings.json SessionStart command at origin/main 9d46552820).

Changes at Migration step 2:

- install.sh runs on Windows. Its MINGW exit (the `uname` case near the top) goes.
- install.sh sets `MSYS=winsymlinks:nativestrict` before its first `ln`. Without it, Git Bash copies a file where install.sh expects a link.

Changes at Migration step 4:

- `merge/install_from_main.sh` moves the pin, then runs `install.sh` on every platform.
- install.ps1 stops making links and the pin, because it is a thin start. On Windows, install.sh makes links when it can, else lands copies, and creates a missing pin (merge-reinstalls-from-main, the reinstall decision).
- No installer writes the post-merge hook (session pick, step 4c). The thin start removes a marked one (`Remove-ThinPostMergeHook` in install.ps1; decision `post-merge-hook-is-a-fallback`, the hook decision, rewritten in step 4c).
- install.sh keeps the copy fallback the old install.ps1 had. On a Windows uname, a local run tries one test link in a scratch folder under the Claude folder (`probe_links` in install.sh). If it fails, the whole run lands copies: each file is copied under a temp name, then renamed over its name. A rerun replaces a changed copy. A skill folder is copied under a temp name on the first run, and refreshed in place on a rerun (`land_refresh`): its files are copied over it, then any path the source lacks is removed. The guard files land as the old install.ps1 landed them (decision `install-hooks-whole`): before any hooks file, `stage_guard_set` (the home the cloud stage uses) writes the stamped guard set into `hooks/guard.d/<id>`; `guard.py` lands first, stamped, and switches to that set; the other hooks files follow. A failed stage lands no guard file and fails the run. The set of the run before stays one more run, and older sets go. The manifest records a copy as a file (a skill folder as a folder hash), and the copy marker rule is the one install.sh already has. If the test link works, every path is linked, and one refused link still fails the run. Mac, Linux and cloud runs never probe.

Departs from: the old install.ps1 retried a failed landing at 2, 4 and 8 s (`Resolve-Failures`) and re-read the stamp of each copied guard file. install.sh retries each rename 8 times, waiting 0.1, 0.2, 0.4, 0.8, 1.6, 3.2 and 3.2 s between tries, about 9.5 s in all (`mv_retry`; owner, 09:45 CST Dec 21, "yes make that change") and does not re-read a stamp. The old install.ps1 also read `CLAUDE_SETTINGS_FORCE_COPY=1` to force copy mode on any machine. install.sh reads it on Windows. With exactly `1`, it skips the link probe and the run lands copies.

## The store-app warning

owner, 2026-12-24 18:28 CST (ruling own-windows-warning-where-app): "C: Only where the store app is installed".

- A local Windows run of install.sh asks PowerShell for `Get-AppxPackage -Name *Claude*`. A result adds `rules/windows-store-app.md` to the user's `rules` folder (`land_app_warning`). Mac, Linux and cloud runs never ask.
- No result, or a failed check, adds nothing and removes nothing. So an added warning stays after the app is removed. The ruling does not cover that case.
- A file of the person's at that name stays as it is.

## Measured

Source: a side session's census and probes, on the owner's Windows PC, 2026-12-15, at main f47749c8ce.

- Census: 50 steps. 24 are in both files: 13 agree, 11 differ. 19 are in install.sh only: 17 cloud, 1 Mac, 1 general (the MINGW exit). 7 are in install.ps1 only.
- The 11 that differ: exit status after a failed link; `__pycache__` in the tree hash; per-file landing; settings.json backup and retries; copy marker; guard-set pattern; pointer form; log field order; source lookup; linked-tree refusal; PATH target.
- Git Bash makes real symlinks only with `MSYS=winsymlinks:nativestrict`. Plain `ln -s` makes a copy.
- install.sh with its MINGW exit removed: exit 0. It landed the same files as install.ps1, plus `bin/rm`: 558 links against 557.
- Before step 1, a rerun of install.sh started about 4,500 subprocesses: basename 2,199, readlink 1,116, tr 585. install.ps1 took 24 s.
- Rerun of install.sh on the owner's PC: 380 s before step 1, 57 s after it (body of PR 4890, step 1).
- The post-merge hook fires on an `--ff-only` merge.
- HKCU\Environment writes from the app's Bash are not redirected by MSIX (probe, 2026-12-15).
- One shard of 40 of `hooks/test_install_src.sh`, on Windows: 6 cases in 3645 s (about 61 min). 2 pass, 4 fail. `case1`, `guardsw1` and `mergepin2` are cloud or dispatch cases. `retired10` fails on a local link-removal bug (Migration step 2e).

Unmeasured:

- The store-app check on a real Windows PC. Its cases in `hooks/test_install_src.sh` use a stub PowerShell.
- install.sh timing on Mac and Linux.
- install.sh rerun time on a Windows runner.
- The copy fallback on a Windows host that refuses a real link. Case `copyfallback1` in `hooks/test_install_src.sh` fakes the refusal with a stub `ln`. No probe is planned: every Windows account the owner uses has Developer Mode on, so no real host of his takes the copy path (owner, 10:27 CST Dec 21); the stub case covers the code.
- The full suite on windows-latest (one shard ran).
- That `nativestrict` fails a link instead of copying it.
- A real-registry run of the `reg.exe` PATH write on Windows CI. The write is built on this branch (migration step 3, PR 4897, the pull request for this branch), and the reg.exe stub cases in `hooks/test_install_src.sh` cover it.
- The `git var GIT_SHELL_PATH` lookup on a Git for Windows runner in CI. It is built (`Get-ThinGitBash` in install.ps1, step 4a) and case `start1` in `install-thin-start.test.ps1` runs it against a stub git. Real git 2.55.0 on the owner's PC printed `C:/Program Files/Git/usr/bin/sh.exe` (probe, 2026-12-16).
- The oldest Git version that has GIT_SHELL_PATH.
- That `retired_case10` in `hooks/test_install_src.sh` passes on Windows after step 2e. This lane did not run it there.

## Session picks

Taken by the session after an Opus refuter said revise on the first leans. Recorded 2026-12-15 17:13 CST.

- Windows PATH (pick 1). install.sh writes the user PATH to HKCU\Environment itself on MINGW. It runs `reg.exe` with `MSYS2_ARG_CONV_EXCL='*'`, because Git Bash rewrites `/v` as a path without it. It keeps the value's type, REG_SZ or REG_EXPAND_SZ, and writes a missing value as REG_EXPAND_SZ. It compares raw entries, with no `%VAR%` expansion, folding case and reading `/` as `\`. It keeps every existing entry byte for byte, empty ones too. Gives up: an entry spelled through a variable may be added twice. It writes nothing in these cases, in `win_user_path` in install.sh:
  - `cygpath -w` fails or prints nothing. The bin folder has no Windows name.
  - `reg.exe query` exits non-zero, with any text other than the English no-such-value text. A localized Windows takes this case for a missing Path value.
  - `reg.exe query` exits 0 but prints no Path line.
  - The Path value is not REG_SZ or REG_EXPAND_SZ.
  - The Path value has a non-ASCII or control character, or a `?`. reg.exe may have changed it on reading.
  - An entry already is the bin folder, after folding case, reading `/` as `\` and dropping trailing `\`. A rerun takes this case.
  - `reg.exe add` fails. Nothing changes.
  - A `--cloud` run never calls it.

  It keeps the `CLAUDE_SETTINGS_USER_ENV_KEY` test override, which the old install.ps1 read: `win_user_path` in install.sh reads it, as `HKCU:\...` or `HKCU\...`, and case `winpath_override1` in `hooks/test_install_src.sh` pins it. It skips its rc-file PATH line on Windows, because Windows PowerShell and cmd do not read that file: the `IS_WINDOWS` branch before the rc-file append in install.sh. The thin install.ps1 does no PATH work: case `start2` in `install-thin-start.test.ps1` pins it. Migration step 3 builds it.
- Git Bash lookup in the thin install.ps1 (pick 2). The thin install.ps1 asks git: `git var GIT_SHELL_PATH` gives `<Git>/usr/bin/sh.exe`. It takes `<Git>`, two folders above the folder that holds sh.exe, and starts `<Git>\bin\bash.exe`. It does not start `usr\bin\bash.exe`, so uname reports MINGW. When that fails, it stops with a named message. It never starts a bare `bash`, which can be the WSL launcher (bare-bash-on-windows-can-resolve-to-the-wsl-stub). It holds no copy of `find_git_bash()` and uses no Python. Gives up: Git versions too old to have GIT_SHELL_PATH. The oldest such version is unknown.
- Post-merge hook removal (pick 3). Recorded 2026-12-15 18:18 CST. install.ps1 removes a post-merge hook it already wrote, and stops writing one. The owner's 11:12 CST ruling says only that there is no post-merge hook. Removing hooks already written is this pick. Migration steps 4a and 4c carry it.
- Whole-install PowerShell cases retire (pick 4). Recorded 2026-12-16 09:22 CST, after a refuter. With the thin start, every Windows install runs install.sh, so a PowerShell case that runs the whole install.ps1 tests only the thin start. Those cases retire in step 4d, and Windows CI runs their bash twins. `lock1sh` does not join them: it fails on Windows under Git Bash, and the cause is unmeasured (note lock1sh-fails-windows).

## Migration

Each step is one PR, in this order.

1. Built (PR 4890). Speed up install.sh. Replace the per-file program starts (basename, readlink, tr; about 4,500 a run) with shell built-ins. Results stay the same. The Windows rerun fell from 380 s to 57 s on the owner's PC.
2. Fix install.sh defects. Each fix goes red, then green.
   a. install.sh has no MINGW exit. It sets `MSYS=winsymlinks:nativestrict` for the three Windows unames, and adds it after a value of the person's own. `hooks/test_install_windows.sh` pins the export; no case yet pins the append.
   b. `land_dir` skips `bin/rm` on Windows.
   c. A failed link exits non-zero on a local run: `land_failed` sets `INSTALL_FAILED` on every run, and the last `exit` reads it. A kept folder of the owner's in `land_dir` is no failure: it blocks retiring in that folder only, and a local run with only keeps exits 0. On a local run `retire_blocked` reads only the folder's own landing failure; a cloud run with any failure still removes nothing.
   d. install.sh writes `COPY_MARKER` only when `INSTALL_FAILED` is 0: the `: > "$COPY_MARKER"` line near the end of install.sh.
   e. `retired10` (suite function `retired_case10` in `hooks/test_install_src.sh`) passes on Windows with the `nativestrict` export, the `MSYS` block near the top of install.sh.
   f. A local link is made under a temp name (`land_link`), then renamed over its name. A failed link leaves the file there as it was. The first-run backup of a person's file is a copy taken before the rename. A real folder at the name is the one case with a gap: a rename cannot replace a folder.
3. Move the Windows PATH into install.sh (pick 1 under Session picks). On MINGW, install.sh writes the user PATH as that pick says, and skips its rc-file PATH line on Windows. In this step, move the PATH cases in the PowerShell install suite to the bash suite, hooks/test_install_src.sh. Step 5 deletes that suite, so the move comes first.
4. Start Windows from install.ps1 and merge/install_from_main.sh.
   a. install.ps1 becomes a thin start. It does no PATH work, it finds Git Bash as pick 2 under Session picks says, and it removes a post-merge hook already written (pick 3 under Session picks).
   b. merge/install_from_main.sh runs install.sh on every platform. It stops dispatching to install.ps1.
   c. install.ps1 stops writing the post-merge hook, and removes one it wrote (pick 3 under Session picks). The owner's 2026-12-15 11:12 CST ruling says only that there is no post-merge hook. This step rewrites post-merge-hook-is-a-fallback in the same PR.
   d. Retire the PowerShell cases that run the whole install.ps1 on Windows (pick 4 under Session picks). The CI step `Install no-gap test, Windows PowerShell 5.1` goes with the PowerShell no-gap suite, whose no-gap case lives on as `putfile_nogap1` in `hooks/test_install_src.sh`. The bash twins run on windows-latest in the `checks-windows` job, through `hooks/test_install_src.sh`: `caseF1`, `caseG1`, `putfile_nogap1`, `winpath_table`, `winpath_twice1`, `winpath_override1`, `winpath_rc1`, `mvretry1`, `mvretry2`, `mvretry3`, `copyfallback1`, `copystall1` and `linkstall1`. The test suite exports `MSYS=winsymlinks:nativestrict` as install.sh does, so its link cases run on a Windows PC that can make links.
5. Built (PR 5055, the PR for this step). Deleted install.ps1's old body and the PowerShell install suite, whose cases only load single functions from that body. `install-set.test.ps1` and `install-bin-eol.test.ps1` stay: since step 4d they test `testing/SharedRead.ps1` and a CR scan of tracked scripts, and call nothing in install.ps1. The thin start is the one install file in PowerShell; `install-thin-start.test.ps1` still runs.

Plan: docs/decisions/install-sh-stays-off-windows.md#migration (all)
Kind: build
Home: install.sh
Home: install.ps1
Home: merge/install_from_main.sh
Home: hooks/git_bash.py
Home: settings.json
