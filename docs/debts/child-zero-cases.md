# Strict passes a child suite that runs no case

- **What.** The rule: A test file with a TestCase runs its cases when run directly (calls unittest.main). A breach that passes today: A child's tests/test_api.py defines a TestCase with no unittest.main(), and its CI step `python3 tests/test_api.py` exits 0 with zero cases. Another: A child tests/test_x.py with a TestCase and no `unittest.main()`: `python3 tests/test_x.py` exits 0. Another: A child test_x.py has a TestCase and no unittest.main, and CI runs `python test_x.py`. Seen on 2026-12-26: No silent breach found. Several degen-deploy/tests/server files have no unittest.main (e.g. test_jd_routes.py), but degen-deploy/Makefile:115-118 runs tests/run.py, which fails a module that loads no test.
- **Where.** lint/check_suites_have_main.py; decision zero-cases-fail; ci-hygiene step 10.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Run check_suites_have_main --root <child> in strict, with *_test.py added to its file set. Also: Add a strict group that runs `check_suites_have_main.py --root <child>`. Also: Run check_suites_have_main over the child in strict. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 16, 34, 92
