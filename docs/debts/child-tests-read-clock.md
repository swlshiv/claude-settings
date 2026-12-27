# Strict reads no child test that asserts on the real date

- **What.** The rule: An assert never reads the real date or time zone. A breach that passes today: `assert due_date > datetime.date.today()` in a child test.
- **Where.** decision test-practices P5.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Teach find_time_pinned the date reads and run it in the strict group of item 1. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 43
