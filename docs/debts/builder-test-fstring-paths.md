# A builder writes a test file through an f-string, a concatenation or a path parameter

- **What.** `_py_paths` yields nothing for an f-string, a `+` concatenation or a path parameter. So `open(f'tests/guard/{name}.py','w')`, and a `save(path)` helper called with a test path, pass rule `builder-test-edit`. A parameter that shares its name with a module-level test path also passes, because `_py_env_at` binds each parameter as unknown inside its function. The same scan serves the protected-path, checkout and handoff guards.
- **Where.** `hooks/guard_frozen.py` `_py_paths` and `_py_env_at`.
- **Decision.** `builders-cannot-edit-tests` (a builder never edits a test file).
- **Retire.** Closes when a row in `hooks/test_guard.py` family `paths` refuses each form.
