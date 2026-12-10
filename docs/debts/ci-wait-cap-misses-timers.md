# The CI-wait cap guard reads send_later only

- **What.** The guard refuses a CI check-in past the 55-minute cap only when it is `send_later`. A CronCreate or ScheduleWakeup check-in past 55 minutes passes, though the Stop block says never past 55 minutes.
- **Where.** Rule `ci-wait-cap`, in `hooks/guard_ci_wait.py` (`CI_WAIT_TOOL` is the `send_later` name only). The cap is in `hooks/ci_wait_cap.json`, read through `hooks/ci_wait_cap.py`.
- **Decision.** `ci-wait-reads-run-status` (CI waits read the run status; its desktop remedy names CronCreate or ScheduleWakeup for the green check-in).
- **Retire.** Closes when a case in `hooks/test_guard.py` shows the guard refusing a CronCreate or ScheduleWakeup CI check-in past `cap_minutes()`, as it refuses a `send_later`.

# checkin_minutes_ahead reads no CronCreate schedule

- **What.** `checkin_minutes_ahead` in `hooks/stall_watch.py` reads `delay_minutes`, `delaySeconds` and `at`, and reads no CronCreate schedule. A CronCreate set before the 30-minute crossing that fires after it reads as firing at its call time, so it does not clear the agent block (read from code, not run).
- **Retire.** Closes when a case in `hooks/test_stall_watch_stop.py` shows `checkin_minutes_ahead` reading a CronCreate fire time. The block naming only a check-in it does read also closes it.
