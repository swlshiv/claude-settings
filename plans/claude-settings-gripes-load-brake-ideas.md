# Load brake and compile brake: ideas from a blind Opus agent

Owner ask, 14:20 CST 2026-11-23 (Sim Manager interview): ask a blind Opus agent how best to build a compile load brake, and the load brake overall, for a repo used on several devices and environments (cloud included); then give it the repo context; record all of its ideas. Owner-decisions entry: "No guard enforces the compile load gate".

## Phase 1: blind (no repo read), Plan agent on Opus, 14:17 CST 2026-11-23

Recommendation: cap how many compiles run at once with kernel-held lock files, and cap each build's own job count. Use load signals only as a start gate on new agents. Likely cause of load past 70: builds multiplying (each xcodebuild or swift build starts about one job per core, so 8 builds ask for 8x the cores). Memory stayed under its line because CPU, not memory, was oversubscribed; a memory-only brake misses this.

Ideas (gain / cost):
1. Load average divided by cores. Gain: free on Mac and Linux (`sysctl vm.loadavg`, `/proc/loadavg`). Cost: trails real load by about a minute; on Linux counts disk waits; in a container shows the host's load (constant false alarm); Windows has none.
2. CPU idle from two samples. Gain: current. Cost: each read waits 100-500 ms and is noisy; hooks pay that every check.
3. Per-core load. Gain: little. Cost: Mac efficiency cores look busy when fine; skip.
4. Pressure stall info (PSI, `/proc/pressure/{cpu,memory,io}` "some avg10"; cgroup v2 `cpu.pressure` in a container). Gain: best signal; measures stalls directly, one file read, cgroup-aware. Cost: Linux only.
5. Mac memory pressure (`sysctl kern.memorystatus_vm_pressure_level`: 1, 2, 4) plus swap use. Gain: cheap and true ("free memory" is false on a Mac). Cost: does not see CPU oversubscription.
6. Windows: `GlobalMemoryStatusEx` and an idle delta from `GetSystemTimes` via ctypes. Gain: no PowerShell (`Get-Counter` takes about 1 s). Cost: ctypes code; no queue-length signal without PDH.
7. Disk free space. Gain: prevents the full-disk failure. Cost: one `statvfs`. Gate on a floor such as 15 GB, not a ratio.
8. Thermal. Gain: low (a symptom of the others). Cost: needs root or a compiled helper on Apple silicon; skip unless measured.
9. I/O. PSI io on Linux; `iostat` slow on Mac. Rarely the binding limit; skip outside Linux.
10. Count running compile processes (`swift-frontend`, `clang`, `node`, `pytest`, `xcodebuild`) with `pgrep`. Gain: measures what is capped, no state, nothing stale. Cost: name list upkeep; counts the owner's hand-run builds too.
11. Cap each build's jobs (`xcodebuild -jobs`, `swift build -j`, `MAKEFLAGS`, `CMAKE_BUILD_PARALLEL_LEVEL`, `npm_config_jobs`, `pytest -n`). Gain: the largest single fix, no state; ends the multiplying. Cost: one build alone runs slower; per-tool flags.
12. Lower compile priority (`taskpolicy -b`/`nice` on Mac, `nice` on Linux, BELOW_NORMAL on Windows). Gain: interactive sessions stay responsive. Cost: compiles slow under contention (the goal).
13. Start gate (PreToolUse refusal over a line). Gain: simple. Cost: retries or spins; lagging signals; false alarm after a burst passed.
14. Write limit (block Edit/Write under load). Gain: almost none. Cost: high false alarms. Reject.
15. Slots: N lock files taken with `fcntl.flock` (Mac, Linux) or `LockFileEx`/`msvcrt.locking` (Windows). Gain: exact Mac-wide cap, no daemon; the kernel frees a dead holder's lock. Cost: a hung build holds its slot; the wait spends the Bash timeout.
16. Queue (the slot wrapper blocks until a slot frees). Gain: no model retry loop. Cost: not served in order; the wait must stay under the tool timeout, then exit "busy, run in background or retry".
17. Gate agent spawns on pressure. Gain: hits the cause (fan-out). Cost: would block cheap Explore agents; gate builder roles only.
18. Slot count N = effective CPUs / jobs per build, read at take time. Gain: one design for every device. Cost: effective CPUs differ per platform.
19. Cloud containers: read cgroup `cpu.max`, `memory.max`, `cpu.pressure`; use `sched_getaffinity`, never `os.cpu_count()`; never the load average. Gain: correct readings. Cost: cgroup v1/v2 fallback.
20. Hysteresis. Gain: less flapping. Cost: stored state; stateless form: refuse only when load1 > load5 and rising.
21. Owner override `brake off 2h` caught by a UserPromptSubmit hook that writes an expiry file Claude cannot touch. Gain: fits the existing owner override. Cost: one file, one check.
22. Failed reading. Fail closed stalls every compile on every machine (recovery depends on the state it recovers); fail open loses the brake for that run. A brake guards performance, not safety: lean fail open per signal; slots still apply; if the slot folder fails, run unbraked with one warning line.

Recommended design:
- Layer 1, always on, every platform: cap each build's jobs (idea 11) to about P-cores / N; run compiles at low priority (idea 12).
- Layer 2, compile brake: a PreToolUse hook rewrites compile commands to `brake run --class compile -- <cmd>`, which takes one of N kernel-held slot locks under `~/.claude/run/slots/`, waits at most about 90 s, then exits with a message saying what to do.
- Layer 3, load brake: a start gate on spawning builder agents only. Linux: PSI cpu some avg10 over a line. Mac: load1/ncpu over about 3 and rising, or memory pressure level 2+. Windows: memory load only. Container: cgroup PSI. Disk below its floor refuses compiles everywhere.
- No write limit, no daemon; signals read only when a matching command or spawn fires; a test proves each check stays under about 20 ms.
- Unknown signal: skipped and named in the message; slot failure: run unbraked with one warning.
- Owner override with expiry skips layers 2 and 3; layer 1 stays.
- False alarms: layer 1 none; layer 2 a hung build holding its slot (give the wrapper a maximum hold time); layer 3 reads lagging signals, so it guards spawns, where waiting is cheap.

Its questions for the owner:
- Should a failed reading let the compile run? It recommends yes. Departs from: the global "a failed read stays UNKNOWN and refuses" wording (about git and CI); the owner should rule whether that covers this brake.
- Should a process count (idea 10) be the cap instead of slots (which see only wrapped commands)? It also counts the owner's hand-run builds. Unmeasured whether that count would have stayed under the cap in the load 70-196 incidents.

## Phase 2: with repo context, fresh Plan agent on Opus, 14:23 CST 2026-11-23

(The message check refused sending the repo to the phase 1 agent, so a fresh Opus Plan agent read the phase 1 answer from this file plus the repo, at origin/main 7968360b07.)

Point: the repo already has 11 of the 22 ideas in whole or part; 7 clash with owner rulings. The real gap is narrow: nothing on main refuses or queues a compile, or caps a build's job count. Revised design: a compile lease in the existing lease tool, a guard rule that sends compiles to it, and a job cap. The load brake does not change.

Premise checks:
- Load 70-196 with memory under its full line: partly holds (spec file lines 7-8 show 103 and 75.6 with about 30% memory free; 196 unknown).
- Guards run on Mac, Windows, Linux, cloud: holds (machine-load-brake:21, :23).
- My brief's summary of the withdrawn spec was wrong: the spec refuses at load 30+, memory free under 25%, disk under 30 GiB, allows one compile at a time, and skips idle. The idle figure and the cap of 3 come from owner-decisions :64/:70 (owner words 11-21 16:58/17:08) and have no home in the repo.
- sim-lease has a load limit: holds (sim-lease:17, :50-52), read through a `sysctl` child process.
- PR 3771 (lane lint refused at 4 per CPU): open, unmerged, no tests; its rule is lanes-run-no-full-ci-job:19.

Already in the repo: Mac memory (idea 5, reads `memorystatus_level`, not the pressure level), Windows memory (6), disk floors (7) in guard.py `_read_memory`, :5351-5354; refusal at a spawn (13, 17) `load_hit` :5477; write refusal at full (14) decision :14-17; lock plus FIFO queue (15, 16) sim-lease:21-30 and guard_core.py:2258 for Windows; owner override (21) owner-override:42 (the brake is not in the never-lifted list, :24); a failed read counts as normal (22) :12; load average (1) outside the brake in sim-lease, lint rule :19, merge.py:3782; cloud reads (19) partly (`/` and `/proc/meminfo`, not cgroup files).

Clashes with owner rulings:
- Idea 1 and layer 3's Mac part: machine-load-brake:23 "Never the load average... No brake reads it" (owner 10-25, :5); ios-apps SKILL.md:71 "Load average does not limit a build" (owner 11-02 21:28).
- Idea 2: :5 "a 200 ms sample is noise"; :30 "No read waits".
- Idea 10: :23 "No platform starts a child process"; :30 pins zero child processes; `pgrep` breaks both.
- Idea 14: :14 and :17 (owner 10-26, 10-27 option a).
- Ideas 15 and 18 (a Mac-wide count cap): SKILL.md:71 one build per session (coordinator 11-03); `sims-load-brake-only` (owner 11-12 21:59) dropped count caps for simulators; lanes-run-no-full-ci-job:19 "There is no count cap".
- Idea 7's 15 GB compile floor: debt `build-disk-guard` (owner 10-11) says the compile floor waits for a measured value.
- The "under 20 ms" cost test: test-practices P5 says ask before adding a timed test; the repo pins counts (:30).

Changes after reading:
- Dropped the fail-open question (:12 and `build-disk-guard` answer it).
- No new `brake run` tool: the compile lease extends sim-lease's FIFO queue and dead-pid cleanup (one home per capability). "Gate" is in GLOSSARY.md's Not column.
- The guard refuses a compile run outside the lease tool and names it (the `sim-test-is-the-one-boot-path` route-rule pattern), instead of rewriting the command; stall_watch.py:789 already rewrites background Bash calls, and two rewrites combining is unknown.
- The wrapper must stay readable by the other guard rules: `nice` is read (guard_core.py:373, :379), `taskpolicy` is not.
- The spawn refusal stays as `load_hit` today (memory and disk), with no load-average check.

New ideas:
- One home for reading load average (three readers today; sim-lease's starts a child process); use `os.getloadavg`.
- Burst grants: a FIFO queue granting on a lagging reading lets every waiter in within seconds; needs a spacing rule or a count.
- The lease can enforce SKILL.md:71 (one build per session) keyed by `--session`; today it is prose with no check.
- The lease prints the job count for the build, so the job cap has one source.
- Cloud memory may be the host's: compare `MemTotal` with `/sys/fs/cgroup/memory.max` in a cloud session (unmeasured).
- `taskpolicy -b` likely keeps work on efficiency cores; use `nice -n 10` (unmeasured).

Revised design:
1. A `compile` class in the lease home (sim-lease, or a sibling sharing its State code): strict FIFO, cleanup on each call, wait under the Bash timeout, then exit 1 naming the holders.
2. A guard rule: a Bash `xcodebuild`, `swift build|test` or `make native-*` not under the lease tool is refused, naming the tool; a typed override lifts it.
3. The wrapper runs the build under `nice` with `-jobs`/`-j` = CPUs / live leases, floor 2.
4. The machine-load brake does not change.
5. A failed read grants the lease.
6. Cloud and CI are no-ops (as sim-lease:24).
7. Cost: one flock and one JSON read per poll; no daemon, no log; tests pin counts.
8. Tests prove red first through `bin/red-run` (test-practices P2) and assert the grant or refusal itself (P1).

Its questions for the owner:
- Q1. Do the owner's 11-21 16:58/17:08 words supersede SKILL.md:71 and machine-load-brake:23 for compiles? Gain: the limit fits the 70-196 incident. Loss: load average lags; :23 records 107 on 15 cores at half idle.
- Q2. Grant rule: a count from CPUs, or a load bar as for simulators? Count: exact, no lag; but an idle Mac still waits, against the 11-12 simulator ruling's direction. Load bar: matches simulators and lints; needs grant spacing.
- Q3. Cap unit: per session (SKILL.md:71, enforceable now), per agent (the spec; stops more fan-out), or Mac-wide?
- Q4. Does a lease wait inside a running agent count as braking it below full, against :17 (option a, 10-27)? Gain: stops the fan-out. Loss: departs from that ruling.
- Q5. Compile disk floor: wait for the measurement `build-disk-guard` requires, or set it now from the 11-22 failures at 22-26 GiB? Gain: no full-disk failures mid-build. Loss: an unmeasured line may refuse builds on a disk with room.
- Q6. Refuse direct compiles, or rewrite them through the wrapper? Refusal: follows the simulator route rule, avoids colliding with the stall-watch rewrite; loss: one extra failed call when a session forgets the tool.
