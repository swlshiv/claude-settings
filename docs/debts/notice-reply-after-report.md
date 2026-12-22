# A long reply to a notice after a report goes unjudged

- **What.** After an accepted report, a long reply to a background notice in the same turn is judged by neither the report check nor the one-line relay check. The harm is noise, not a lost report.
- **Where.** `_stop_hook` in `lint/report_guard.py`: the turn still counts as landed, and `relay_reply_problem` runs only on the unlanded path.
- **Decision.** `guard-remedy-not-to-owner` (which reports a landed turn owes).
- **Retire.** The one-line relay check judges that reply. A case in `lint/test_report_guard_landing.py` shows the refusal.
