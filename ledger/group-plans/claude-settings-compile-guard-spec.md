# Compile and disk guards: spec (claude-settings)

From: the Degen Coordinator, 2026-11-22 00:45 CST. Relayed as an owner ask: "build the compile and disk guards well, and say why the load brake did not kick in". This differs from the owner's ruling to the gripes keeper at 20:30 CST 2026-11-21 ("Just track it"); see Status.
Gripes: "No guard enforces the compile load gate", "Agent worktrees pile up", "Xcode DerivedData left behind", in `claude-settings-gripes.md`.

## Why the load brake did not fire
The Degen Coordinator measured this from `hooks/guard.py` lines 4972-5000 and `df`.
1. The brake reads memory (busy above 85%, full above 95%) and disk free (busy under min(10%, 15 GB), full under min(5%, 5 GB)). It never reads CPU load, idle % or compile count. The peaks were load 103 (16:13) and 75.6 (19:50 CST), with idle at 0% but about 30% memory free, which is below both thresholds. So the brake saw a normal machine.
2. Disk: the Data volume had 6.8-10 GiB free at 22:19 CST. That is "busy" (under 15 GB) but not "full" (under 5 GB). Busy refuses only Workflow and explicit background Agent calls. The guard's own comment says a call that leaves that flag out still runs in the background in the desktop harness, so busy never slowed an Agent call. In practice, busy did nothing here.
3. It gates lane and agent starts, and a running agent's shell and file writes only when full. It never gates the compile itself (`xcodebuild`, `swift build`/`swift test`, `make native-*`, `sim-test` build), which is what burns CPU and writes a 4.5 GiB `.build` per worktree.
4. The coordinator, triage and the batch runner are exempt on their own calls, and PreToolUse never sees `start_session`. The disk read itself is correct: `shutil.disk_usage` on ~ matches /System/Volumes/Data (926 GiB).

## Spec
Every read happens on demand at the call, with no timer and no watcher process (rule outcomes-mechanize-rules).
- **A. compile-gate guard.** PreToolUse on Bash commands matching `xcodebuild`, `swift build|test|package`, `make native-*` or `sim-test`. It denies the call when any of these holds:
  - 1-min load >= cores x 2. This Mac has 15 cores; 30 is the working value, unmeasured as optimal. Read it from sysctl vm.loadavg and hw.ncpu.
  - memory free < 25% (`memory_pressure`).
  - data-volume free < 30 GiB (`shutil.disk_usage(~)`).
  Skip idle %: a `top -l 2` sample takes about 4 s.
  Remedy text: "Mac is loaded (load N, mem free X%, disk free Y GiB): wait and re-read; one compile at a time; remove finished agent worktrees." The remedy never names the forbidden target.
- **B. one compile at a time.** Deny a second compile when `xcodebuild` or `swift-build` is already running (pgrep), unless the owner typed override. At 19:50 CST one lane ran two agent compiles at once, with 15-25 swift-frontend processes and load 75. Debt: one-xcode-build-no-check.
- **C. disk floors.** Raise the brake's full floor from 5 GB to 20 GiB, and make busy (under 40 GiB) refuse compile commands through A. At 6.8 GiB free, one more 4.5 GiB cache would have failed builds mid-flight.
- **D. worktree lifecycle.** A post-agent hook unlocks a finished, clean, pushed agent worktree (only when the lock reason names the parent's own pid) and removes it. Also refuse removing any worktree with a live agent or a lease marker. Measured: finished agents leave worktrees locked under the parent pid, and a lane freed about 19 GiB each time by unlocking and removing them.
- **E. janitor `--caches-only` mode.** It deletes `native/DegenKit/.build` and `native/build` inside kept worktrees (dirty or unmerged). 61 of 129 worktrees were kept as unmerged, and a normal sweep would remove 1. Measured: 26 DegenKit `.build` folders held 118 GiB at 22:47 CST, and 20 held 89.8 GiB at 00:06 CST.
- **F. shared cache.** Evaluate a per-lane slot pool: 2-3 fixed-path worktrees with a warm `.build`, where a worker takes a lock and checks out a detached sha. A shared `--scratch-path` does not work, because SwiftPM takes an exclusive lock and parallel builds wait in turn. This comes from a blind Opus review at 00:29 CST, with the flags checked on Swift 6.4.2 and Xcode 27.2; the savings are unmeasured. The Degen phone-speed lane is measuring `-debug-info-format none --disable-index-store` and the xcodebuild index and dwarf settings, and will send numbers.
- **G. tests.** Each guard goes red on its planted case: load 31 plus a compile command, 29 GiB free plus a compile command, and a second xcodebuild running at once. It stays green on a read-only command (git, ls, df) at the same load, so it does not cry wolf. A reading that cannot be taken counts as normal, as in the existing brake.
- **H. cost per guard call.** One loadavg read, one df, one pgrep and one memory_pressure, about 0.1 s in all. No files are written and no process is started.

## Update 2026-11-22 17:58 CST (Degen Coordinator, owner asked: "please clear that")
Withdrawn as a build request at 17:57 CST. The owner told Degen not to touch claude-settings. The measures below are kept as evidence only.
- Incident: the Mac disk fell under the 30 GiB build gate three times today (22, 23 and 26 GiB free), so every compile in three repos waited. Each finished agent leaves a ~5 GB `native/DegenKit/.build` behind. About 29 GB was cleared by hand, and it keeps coming back. Degen's `.claude/worktrees` held 185 GB in 85 worktrees, and the janitor sweep kept every one (34 dirty, 42 unreadable-subject).
- Owner rule, as relayed: below 15 GiB free, stop and remove finished agent worktrees.
- D2, at agent end: once the agent's work is pushed, remove its own worktree's `.build`. Act only under that agent's own pid lock.
- E2, a janitor build-output mode: delete `.build` and DerivedData folders, never source and never a worktree. It only touches worktrees with no live session, no lock and nothing modified in 3 hours. It runs when /System/Volumes/Data has under 35 GiB free, prints a dry-run line first, and logs what it freed.
- G2, a test on a fake worktree tree: a recent `.build` and a locked worktree are kept, and an idle one is cleared.
- No new long-lived process: it runs from the existing sweep or at agent end.

## Status
Not built. Owner ruling 00:55 CST 2026-11-22: "i want claude-settings to build the guards". The claude-settings session owns the build; the gripes keeper tracks it only. Owner, 12:34 CST 2026-11-22: the gripes keeper does not start that session.
