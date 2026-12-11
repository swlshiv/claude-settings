# Guard cases read the real clock in verdicts

- **What.** Six guard verdicts read the real clock, date or time-zone offset, so a run can pass or fail on timing or on the day it runs. Two fixtures take their dates from the real clock.
- **Where.** Verdict sites, all under `tests/guard/`:
  - `s30130-rule9.py:544-550`: an elapsed bound against a hung `gh`.
  - `s36081-fail-closed.py:238-241`: the real date and time-zone offset in the verdict.
  - `s25798-page-item-design.py:364`: a real 0.6 s sleep against a 1.0 s budget.
  - `s35192-mask-script.py:160`: a 2.0 s wall-clock bound.
  - `s13406-merge.py`: a 3.5 s fake, a 13 s compare delay, and a max-seconds line at 405.
  - `s16449-records-page-ready.py:126`: a 75 s delay in a fake.
  - `s00442-misc.py`: a fake `gh` that sleeps, and 4 `time.time` reads.
  - Fixtures from the real clock: `s41900-simulator.py` (2) and `s25010-impeccable.py:313`.
  
  Allowed, not verdicts: hang-guard timeouts (about 100 in `s05163-kill.py`) and 95 wait caps. Not violations: 102 `sleep` and 48 `date` strings in command text that the guard judges.
- **Decision.** `test-practices`, P5: a verdict that depends on elapsed time uses a synthetic clock. A date or time-zone read is a real clock too. A fixture and its judge share one injected clock.
- **Retire.** Inject the clock at each site above. Then extend `lint/test_find_time_pinned.py` so it lists date, time-zone and `time.time` reads in a verdict, and lists none under `tests/guard`. The scanner gap is the debt time-scanner-blind-to-checks.
