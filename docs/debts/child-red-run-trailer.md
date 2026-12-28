# The tests-first row passes a test commit with no red run

- **What.** A test commit of a child states its red run in a `Red-run:` line. The hand row `tests-first` passes a test commit with no such line when it comes before the product change.
- **Where.** `lint/check_red_run.py`; `hand:tests-first`.
- **Decision.** `red-run-trailer-on-test-commits` (each commit that adds a test says how it was seen red).
- **Retire.** The row asks for the line on each test commit, or the table says why a child needs none. A case in `lint/test_compliance_probes.py` shows the breach red.
