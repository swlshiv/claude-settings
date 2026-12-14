# The read of the whole guard history is slow at a Stop

**What.** In a session with many background merges, the read of the whole history costs up to 23 s at a Stop.

**Where.** `lint/report_guard.py`, the read of the whole history at a Stop.

**Decision.** `none`.

**Retire.** The Stop read is bounded, and the case that shows it is in `lint/test_report_guard.py`.

Seen: 2026-12-12 x1
