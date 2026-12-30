# An open ruling whose only step is dropped leaves the past-ruling check

- **What.** Since PR 6073, `lint/ruled_store.py` ends an open owner ruling when every step it names is done or dropped. The ruling then leaves `open_entries`, `check` does not flag it, and it governs no guard. A ruling that must outlast its step, such as a lasting "no" or "leave as is", drops out of the session-start block and the past-ruling search with no sign, so a session could ask the owner again. Measured 2026-12-30 on origin/roadmap: seven open rulings named only dropped steps. Triage took the step off those seven (roadmap 226316e3c8), so the gap is the next one.
- **Where.** `lint/ruled_store.py`: `_drop_done`, `open_entries`, `_ended`, `_governs`.
- **Decision.** `ruled-store-one-home` (the one store of owner rulings not yet on main, and its only reader).
- **Checked in code.** `ENDED_STEP` is `("done", "dropped")` and `_ended` is the one ended test, at origin/main `4caf47e65a`.
- **Likely fix.** A ruling that must outlast its step has a record, or no `step`. `ruled_store.py check` flags an open ruling whose steps have all ended, or the drop of a step names the rulings it ends.
- **Retire.** A case in `lint/test_ruled_store.py` shows it closed: when a step is dropped, an open ruling that names only that step is reported, by `check` or by the drop. The `check` route re-points `test_an_open_entry_on_an_ended_step_is_no_problem`, which pins no report for a dropped step. No such case exists yet.
