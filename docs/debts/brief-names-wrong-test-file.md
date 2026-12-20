# A spawn brief can name a test file that does not hold the cases it points at

- **What.** A brief told a test-author to put cases in `hooks/test_stall_watch.py` and to copy the shape of a helper that lives in `hooks/test_stall_watch_stop.py`. The test-author spent a run reading the wrong file, and the first brief's park report found no cases. Claude writes such briefs in normal work: it names a suite from memory of a similar file name.
- **Where.** The agent spawn guard in `hooks/guard_merge.py`, where a brief is read before the spawn.
- **Decision.** `spawn-searches-existing-builds` (a build spawn names the prior work it searched).
- **Retire.** The spawn guard refuses a test-author brief that names a test file and a helper or case name that file does not hold, with a case in `hooks/test_guard.py`.

Seen: 2026-12-20 x1
