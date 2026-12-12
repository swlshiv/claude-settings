# Brake reads memory pressure (Plan opus, 21:41 CST Nov 25; owner ask 21:37)

**Point: don't brake on swap in use. It stays high after the stall ends, so it would cry wolf. Read the OS's own memory-pressure state instead, one read per call, and make its warning level refuse start calls even when memory reads low. The compile slots would not have stopped tonight.**

Premises (code at origin/main e300935d91, measured 21:38–21:40 CST)
- P1 [ruling] CPU and load average are out of the brake. Source: machine-load-brake.md:5,:23. Ruling 309a's home is a plan, docs/plans/align-watchers.md:146, and that plan marks Q6 open. **Holds.** Pressure is a memory reading. Whether 309a covers it is ambiguous; the owner decides.
- P2 [ruling] No size budgets or growth checks (owner 19:09). No home found. **Holds:** a pressure level is neither.
- P3 [notes] Swap was 9.5 of 10 GB. **Fails as a fixed total:** it read 12288M at 21:38 and 11264M at 21:40. A share of swap total means nothing on the Mac, so any swap share must use physical RAM (24 GB) as its base.
- P4 [notes] Memory under the 85% line is why nothing was braked. **Fails in part:** busy never refuses a desktop Agent call (guard.py:5573-5575, decision :8), and a lint start is judged only at full (guard.py:5519-5532). Memory at 90% would not have braked tonight either.
- P5 [notes] The Windows page-file fields are already in `_read_memory`. **Fails in part:** the struct is read (guard.py:5439-5447), but `ullTotalPageFile`/`ullAvailPageFile` are the commit limit and the free commit, not page-file use. That comes from my memory of the Microsoft docs and is unverified here.
- P6 [notes] Compile slots are planned, not built. **Holds:** no `compile` in hooks/lease.py or lease.md on main.

Measured: at 21:38, swap used 10568M, `kern.memorystatus_vm_pressure_level` 2 (warn), memory 68% used, load 63. At 21:40, swap used 10611M, pressure 1 (normal), memory 35% used, load 28. Swap stayed up; pressure fell. 123 Python processes, 0 compiles (pgrep), 5 lane-lint pids, 18 test_guard. Where the other ~100 came from is unknown.

1. Reads per platform. Each is one call inside `read_load` (guard.py:5481), with no child process, no file write and no second sample.
   - Mac: `kern.memorystatus_vm_pressure_level` through `sysctlbyname`, like :5466. Values: 1 normal, 2 warn, 4 critical. Cost: one more sysctl per read. `vm.swapusage` is rejected: it is sticky, as measured above.
   - Linux and cloud: `/proc/pressure/memory`, "some avg10". The kernel keeps that average, so one read needs no second sample. Cost: one more file read. A missing file reads None. Whether containers show the file is unmeasured. `SwapTotal`/`SwapFree` would cost no new read (same loop, :5457), but swap in use is sticky there too.
   - Windows: `CreateMemoryResourceNotification` plus `QueryMemoryResourceNotification`, the OS's own low-memory state. Two calls, and the handle closes when the process exits. Unmeasured.
2. The signal that tracks a stall is that OS pressure state. Thresholds: Mac warn and critical as measured above; PSI and Windows lines unmeasured. Act 0 (measure, no code): read all three at a quiet time and during the next heavy batch, then the owner sets the PSI line.
3. It belongs in the brake. Each gate against tonight:
   - swap or memory at busy: no (P4).
   - compile slots: no. They gate only xcodebuild and swift (group-6-plan:27-30), and 0 compiles were running.
   - branch brake-reads-cpu-load (unmerged; lint start refused over 4 load per CPU): no at 45/15 = 3.0, and it conflicts with P1.
   - pressure warn refusing start calls: yes.
   - When the slots are built, their take calls `read_load`, so there is one home for the reading.
4. One lane, `brake-memory-pressure`: test-author, then builder, then reviewer, since it changes a guard verdict.
   - Code: hooks/guard.py. Add a `memory_pressure` key in `read_load` (:5486). Warn refuses Agent, Task, Workflow and lint starts in `load_hit`/`lint_load_hit`. Critical joins `load_full` (:5644), so it also stops running agents.
   - Departs from: decision :8-9 (busy/full only). Warn becomes a start-only refusal. A running agent stays braked at full only (:17). Not blocking.
   - Red tests, in tests/guard/s39497-load-brake.py:
     - Tonight's fixture (memory 68%, warn) refuses a background Agent, a desktop Agent with `run_in_background` left out, a Workflow and a lint start, each naming `load-brake`.
     - Controls: a running agent's write at warn passes; critical refuses it; None passes; memory 97% still refuses.
   - Reader and cost cases:
     - a PSI parse case and a missing-file case;
     - the family pins for zero children and one read, extended to the new read;
     - in hooks/test_guard_load_os.py, a Mac reference (`sysctl -n kern.memorystatus_vm_pressure_level`) and a new Linux one (`cat /proc/pressure/memory`). Windows gets none: no command-line tool shows the notification.
   - Practices: test P1, P3 (named cause), P8 (real fixture), P11 (cases the rule allows), P2 (red first through `bin/red-run`); merge M3, M7.
   - Record lines to rewrite: machine-load-brake.md :5, :7, :8-9, :12, :17, :21, :23, :30; the load-brake paragraph in .claude/rules/hooks.md; the guard.py comment at :5396-5407 and the docstring at :5433.
   - Risks:
     - Warn may also fire in normal use (unmeasured). Act 0 checks that before the merge.
     - Group-6 A1/A2 edit guard.py:5383-5640. No remote branch exists for either, so merge this lane first.

I wrote no files and started no background tasks.
