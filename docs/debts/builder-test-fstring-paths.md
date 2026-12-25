# A builder writes a test file through a join with an unknown piece or a path parameter

- **What.** `_py_paths` yields nothing for a path parameter, or for an f-string or `+` join with a piece it cannot tell. So `open(f'tests/guard/{name}.py','w')` with a loop variable `name`, and a `save(path)` helper called with a test path, pass rule `builder-test-edit`. A parameter that shares its name with a module-level test path also passes, because `_py_env_at` binds each parameter as unknown inside its function. The same scan serves the protected-path, checkout and handoff guards.
- **Where.** `hooks/guard_frozen.py` `_py_paths` and `_py_env_at`.
- **Decision.** `builders-cannot-edit-tests` (a builder never edits a test file).
- **Retire.** Closes when a row in `hooks/test_guard.py` family `paths` refuses each form.
