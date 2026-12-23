# A deliberate change to a non-flag scope output cannot pass the differential

- **What.** `compare_outputs` checks each `NON_FLAG_OUTPUTS` name for equality, `pr_full` among them. Any change is an F6 problem. No trailer covers it: `assert_no_difference` looks up trailers for narrowings only. So a deliberate change to such an output fails the leg.
- **Where.** `lint/test_scope_differential.py` (from #5084, the scope-differential tests PR): `compare_outputs` (the F6 branch) and `DiffModeLeg.assert_no_difference`.
- **Decision.** `none`
- **Retire.** Built: a `Scope-output` trailer names the change. `lint/test_scope_differential.py::FixtureFailureClasses.test_a_named_non_flag_change_passes` shows it. The next change that touches this file deletes it.
