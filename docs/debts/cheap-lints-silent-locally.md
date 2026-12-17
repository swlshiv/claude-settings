# cheap-lints prints nothing during a slow local run

- **What.** On this PC, `cheap-lints --diff origin/main` printed nothing for 10 to 25 minutes in three local runs on 2026-12-16 and 2026-12-17. Each run then finished or was stopped. A reader cannot tell a slow run from a stuck one.
- **Where.** `bin/cheap-lints`: it prints no progress line while its rows run.
- **Decision.** `none`.
- **Retire.** Closed when a slow run prints a progress line as each row starts or ends, shown by a case in `bin/test_cheap_lints.py`. The case is not written yet.

Seen: 2026-12-17 x3
