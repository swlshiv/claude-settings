# A time written into a file can come from memory

**What.** Status: open. Rule `style-time-central-24h` says to read a time from `now-central` or fill `@@NOW@@`, never to write it from memory. No check covers a time that a session writes into a tracked file through the shell or the Write tool. On 2026-12-29 a lane wrote "13:05 CST" into a note at 13:00 CST, from memory. A fix verifier caught it, not a check.

**Where.** Notes, debts and decision records that carry a CST time, written with `printf`, `sed` or Write.

**Decision.** None yet.

**Retire.** A check that refuses, or rewrites, a CST time in a written record that is later than the write itself.
