# A deliberate change to a base output fails the scope differential on main

- **What.** `DiffModeLeg` asserts fixed outputs of the base script, which is main's `.github/scripts/ci-scope.sh`. For example, one case asserts that the base picks `lint/test_check_python_floor.py`, a whole-tree suite. A deliberate change to such an output, a widening of `selector_changed` or a declared drop from `WHOLE_TREE_SUITES`, passes its own PR, because that PR's base is still main's old script. Then the case is red on main's push run and on every later PR. The PR cannot update the assert, because its base still gives the old output. The first PR that changes how CI scope is derived will hit this.
- **Where.** `lint/test_scope_differential.py` (from #5084, the scope-differential tests PR): `DiffModeLeg`'s cases and their base asserts.
- **Decision.** `none`
- **Retire.** Closed when `lint/test_scope_differential.py` holds a case where a deliberate change to one base output passes its own PR, because the leg asserts the relation between the base and head outputs, not fixed outputs of the base.
