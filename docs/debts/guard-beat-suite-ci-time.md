# The guard progress beat suite's 8-minute cap can drop a passing suite

- **What.** A local run of `hooks/test_guard_beat.py` took 744 s on PR 4069 (reap hardening). The CI step Guard progress beat suite has an 8-minute cap. Its 10 measured CI runs took 188-306 s. The new hangup cases add about 80-90 s. First sighted 2026-11-29. On 2026-12-18 the suite passed 87 tests in 480 s in merge-group run 50422112265, hit the cap, and dropped PR 5055 from the queue. Watch the beat step's time on CI.
- **Where.** `.github/workflows/checks.yml`: the step `Guard progress beat suite`, with `timeout-minutes: 8`. The suite is `hooks/test_guard_beat.py`.
- **Decision.** `time-limits-end-hangs-only` (a run stops on time only on a hang, a named event, or a fixed limit).
- **Retire.** The step `Guard progress beat suite` in `.github/workflows/checks.yml` no longer fails a passing suite. Its cap sits well above the suite's measured CI time, or it ends only a silent run, as that decision asks.

Seen: 2026-12-18 x2
