# Why load near 60 trips no brake (machine lane, read only, 23:33-23:45 CST Nov 28)

15 CPUs. Code read on origin/main. No code changed.

## 1. What the brake reads, and when
- Reads memory in use and free disk. Never CPU load (`read_load`, hooks/guard.py; decision `machine-load-brake`, Readings and How it reads: "Never the load average").
- Busy: memory over 85% or free disk under min(10%, 15 GB). Full: over 95% or under min(5%, 5 GB).
- Reads at Agent, Task and Workflow starts, at an agent's or lane session's shell and file writes (refuses at full only), and at a background lint start (full only).
- Busy never stops a desktop Agent call that leaves `run_in_background` out. A command already running is never stopped.
- No gate: `verdict`, `cheap-lints`, `bin/ci-job` steps, `merge --ready` checks, `xcodebuild`, `swift build/test`.
- Load readers: the sim lease (1-min under 60), only for `sim-test`'s own boot; the merge tool, only to stretch a mutation time cap.
- "Start a lane lint only while the 5-minute load is under 4 per CPU" (60 here) is text: "No check holds this rule yet" (decision `lanes-run-no-full-ci-job`). The 5-minute load was 116.6 at 21:13.
- Why no refusal at 60-80: memory read 70% used and 152 GB disk was free at about 23:35, both under busy, so no refusal was due then. Memory and disk at 22:25 are unmeasured. Load alone can never trip it.

## 2. What made the load
Measured now:
- Load 79/48/47 at 23:33, CPU 0.2% idle. `swift-frontend` (22 processes) took 461% of 797% sampled CPU; traced ones ran in Degen worktrees and one `home` agent.
- At the same time: claude-settings merge, guard mutation and lint runs from other lanes (guard split, lane worker, Roles worktrees).
- Memory pressure level 2 (warn); swap 16.8 of 18 GB at 23:34; 61 processes in state U. Likely contributor, unmeasured.
- Self-hosted Mac runner: 0 jobs since 20:00.

Tonight, from wrapped-run logs (20:00-23:35). A lower bound for runs: unwrapped commands are missing, old logs are pruned, an end time is the log's last write, durations are wall time (waits included), and a wrapped run inside another counts twice.
- Peak 12 test and lint runs at once at 21:12; at least 4 alive for 157 of 215 min; at least 8 for 50 min.
- Degen, 627 wrapped min: simulator fold script 236, `swift test` 197, `make native-check` 183.
- claude-settings, 248 or more: merge suite 16 runs 112 min (one 100 min), `cheap-lints` 35 runs 67 min, guard suite 12 runs 64 min.
- Repo unknown: 359 min.
- This lane added load: about 7 runs of the 15-minute ste-lint suite, 2-3 full janitor sweep runs, and 2 install suite runs stopped after about 57 and 37 min. I briefed full local runs.

## 3. Cheapest changes
Replay: tonight's wrapped runs of 1 min or more, first come first served in N slots, durations unchanged (shorter in practice by an unmeasured amount). A cap delays work; it removes none.

| Runs queued | Ruled? | Alive on average | Peak tonight | Slots | Runs that wait | Median / longest wait | Last run ends later |
|---|---|---|---|---|---|---|---|
| A: compile and sim (63) | yes | 3.9 | 7 | 4 | 52 | 6 / 32 min | 29 min |
| A | | | | 3 | 58 | 47 / 91 min | 86 min |
| C: other test and lint (102) | no | 2.2 | 7 | 4 | 31 | 4 / 8 min | 0 |
| C | | | | 3 | 61 | 14 / 28 min | 0 |
| A and C in one shared pool (165) | no | 6.1 | 11 | 6 | 154 | 19 / 35 min | 35 min |
| A and C shared | | | | 4 | 158 | 73 / 131 min | 130 min |

A cap near or under the average alive builds a queue that drains slowly or not at all. Separate pools add up (4 and 4 allow 8 at once); the owner's "one shared sort of system" makes the shared row the honest cost of one cap.

- **A. Build the ruled compile queue** (open-work "Compile lease lane", group-6-plan A4). Owner: "i'm fine with counting from cpus" (14:30 CST Nov 23), "Agents wait in queue" (10:33 CST Nov 24). Its blocker, the git lease tool, is on main (63097de634). Covers the largest share, Degen. Needs a guard-file slot. Slot count: A4 takes it from CPUs and config; the Mac value is the owner's to approve (Q13).
- **B. Briefs stop ordering full local suite runs that CI repeats**: run the case filter, let the PR run prove the suite. Already ruled (`roles-each-layer-proves-once`: "Each layer proves a change once"), so the gap is in how briefs are written. Text only, no code, no new ruling. How many of tonight's runs were repeats is unmeasured (logs do not name the checkout).
- **C. Put the same queue on test and lint runs**, in `verdict`'s own process: no new long-lived process. Cost: a waiting run re-reads the lease on each re-check; reuse the wait A4's take has rather than a second one. Unwrapped runs escape. The compile ruling does not name test suites: owner question.

Not proposed:
- Brake reads load per CPU: reverses `machine-load-brake` ("Never the load average (107 on 15 cores while `top` showed half idle)"). That protects against false refusals. Counter-sample 23:34: load 72.8, 0.2% idle. It would stop new starts only; how often it would have fired is unmeasured. A question on this is already on file, for compiles only (`claude-settings-gripes-owner-decisions.md:78`; I found no answer marked): do not raise a second one.
- The lane-lint 4-per-CPU gate (K30): tonight's logs hold 1 `merge --lane-lint` run of 1 min, so it would have removed almost nothing tonight. It ranks below A for this load.
- `nice`: does not lower load; effect on the owner's apps unmeasured.
- Fewer workers (`ci-job` runs up to 4 lint steps per run; mutation runs default to all 15 CPUs): effect unmeasured; K30 already holds the lint half.

Consequence seen: the session-start pin refresh timed out at 60 s under this load (open-work line); no separate fix proposed.
