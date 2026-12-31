# Windows Defender scans every file our work writes

**What.** Status: open. On the owner's Windows PC, Defender (`MsMpEng`) used about 4 cores (409% of one core) at 2026-12-28 10:5x CST, while the PC sat at 100% busy. Each worktree checkout of this repo writes about 5,262 files (a `git worktree add` measured 2026-12-28 11:20 CST), and Defender scans each one, as it scans each new process start. The owner asked that the brake work keep Defender as light on us as possible (owner, 2026-12-28 11:20 CST: "try your best as part of the brake work on this windows device to ensure we work in such a way that keeps the defender as light on us as possible"). Defender there is under IT policy with tamper protection on, and its exclusions can be read only by an administrator (`Get-MpComputerStatus`, `Get-MpPreference`, 2026-12-28 11:21 CST). So an exclusion is IT's act, not ours. Our lever is how much we write and start. A Defender CPU probe on 2026-12-28 could not rank our work patterns, because Defender's own baseline swung between 3 and 7.5 cores; only short process starts (about 0.3 CPU-seconds each) showed a weak signal.

**Where.** Agent worktrees (`isolation: worktree`, `.claude/worktrees/`), temp and log files written by `bin/verdict` and `compile-queue run`, and short-lived python starts in hooks.

**Decision.** `machine-load-brake` (the machine-load brake).

**Reuse.** Decision `worktree-reuse` has `create` claim a finished agent's tree instead of adding one, so fewer files are written. Defender CPU before and after is unmeasured, so this debt stays open.

**Retire.** A measured cut in Defender CPU during a lane, before and after a change that writes or starts less (such as reusing worktrees or a sparse checkout), recorded in `machine-load-brake`. Or a Dev Drive with Defender's performance mode, set up by IT, measured the same way.
