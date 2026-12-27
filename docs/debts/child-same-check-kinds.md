# Nothing shows that a child runs the same kinds of checks

- **What.** The rule: Every owner repo runs the same kinds of checks, judged by the same outcomes (owner, 2026-10-30). A breach that passes today: A child has tests but no time-pin, zero-case or cost-pin check of any kind, and shared-checks still passes.
- **Where.** decision same-check-kinds; lint/compliance_probes.py CI_SHARED_CHECKS.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** No row of its own. Time-pin comes with the fixed-wait group (lane fixed-wait-row). Zero-case is Holes 16, 34 and 92 (check_suites_have_main.py --root). Cost-pin needs a written reason in the planned rule table. A row for 'the same kinds' would have no fixed list to grade. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: C1
