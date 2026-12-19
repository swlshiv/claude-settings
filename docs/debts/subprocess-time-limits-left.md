# Calls still stop a subprocess on total time, not on a hang

**What.** Many calls outside the tests still set their own total-time `timeout=` on a subprocess, so a slow run on a loaded machine is cut and reads as a failure or as unknown. Owner ruling R2 (2026-11-23): "no arbitrary time limits, only hangs". A call keeps its number only when the number is an outsider's or the owner's: a row of `hooks/limits.json`, or a ruling in a record. Every other call moves to `_nowindow.run_until_hang`, or passes `hang=` to a `hooks/git_reads.py` read. A call inside a hook is on this list too: no ruling gives it a number because the app also bounds the hook.

**Where.** Read the live list with `git grep -nE 'timeout=' -- bin hooks janitor lint merge skills ':!*test_*'`. It also prints waits that start no subprocess, such as a URL open or a model call. By file, the calls are in:

- `janitor/`: `sweep.py`, `session_end_sweep.py`, `prove_agent_end_reap.py`, `install_launchd.py`.
- `merge/merge.py`.
- `bin/`: `cheap-lints`, `ci-job`, `sim-lease`, `wait-pid`.
- `lint/`: `check_debt_retire.py`, `check_stable_readers.py`, `check_tool_pins.py`, `children.py`, `layout.py`, `report_guard.py`, `rule_audit.py`, `ruled_store.py`, `ruling_census.py`, `search_claims.py`.
- `hooks/`: `answered_claims.py`, `ci_wake.py`, `compile_queue.py`, `decision_watch.py`, `gh_app.py`, `git_reads.py`, `guard_kill.py`, `lease.py`, `mail.py` (its owner rows stay), `probe.py`, `ruling_home.py`, `sendmessage_state.py`, `sim_boot_record.py`, `stall_watch.py`, `stale_install.py` (its row stays), `swlshiv_precompaction.py`, `_nowindow.py`.
- `skills/waiting-page/`: `page_check.py`, `stale_pages.py`.

**Decision.** `hang-stop` (a run stops on a hang, not on total time).

**Retire.** None yet. Close when each call above moved, or its number is a row in `hooks/limits.json` or a ruling in a record.
