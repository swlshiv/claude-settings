# The stamp suite hits its default cap on this PC

- **What.** The stamp suite hits its 180 s default cap on this PC: the 2026-12-04 01:40 CST mutant run hit it, and the control took 204 s. Every run here needs `STAMP_SUITE_CAP_S=600` set to pass.
- **Where.** `actions/stamp/suite_watchdog.mjs`: `DEFAULT_CAP_S` at :52, and the read of `STAMP_SUITE_CAP_S` at :317.
- **Decision.** none
- **Retire.** Closes when the default cap clears the slowest run here with margin, or the suite runs under 180 s on this PC. Runnable test, not yet written: `actions/stamp/test_stamp.mjs`.

Seen: 2026-12-04 x1
