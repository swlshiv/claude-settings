# The report guard takes a measured conflict with no measure

- **What.** `lint/report_guard.py` passes an Unstarted wait that says "measured conflict in <file>" when the file name parses. It reads no measure: no merge-tree run, no diff, no command output and no run id. On 2026-12-22 a session wrote that wording about a draft PR that blocks nothing, and the guard passed it.
- **Where.** `lint/report_guard.py`: `_checkable_wait` (the measured-conflict branch), `_MEASURED_CONFLICT_RE`, `_names_a_file`, and the `UNSTARTED_FILE_REASON` text.
- **Decision.** `guard-remedy-not-to-owner` (the accepted wordings of a measured conflict).
- **Retire.** Close when the guard refuses a conflict wait that names no source the transcript shows this session read, as the `(measured)` line does (`lint/report_guard.py`, line 74), and a case in `lint/test_report_guard.py` pins the refusal.
