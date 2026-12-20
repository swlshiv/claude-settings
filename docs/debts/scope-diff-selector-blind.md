# The differential compares a selector's suite picks only on fixed paths

- **What.** Suite lists are compared only in `DiffModeLeg`'s own cases. `EveryPath` and `SampleDifferential` run each path in SCOPE_FILES mode, where `suites` is always `all`. So a change to the selector (`hooks/mutate_guard.py`) that picks fewer suites for a path outside those cases passes the whole differential. The selector cases use the selector's own file, where both sides read `all`, so they compare no pick.
- **Where.** `lint/test_scope_differential.py` (from #5084, the scope-differential tests PR): `DiffModeLeg`'s selector cases, `EveryPath`, and `SampleDifferential`.
- **Decision.** `none`
- **Retire.** Closed when `lint/test_scope_differential.py` holds a case where a selector change that drops a pick for a path outside the fixed cases fails without a trailer.
