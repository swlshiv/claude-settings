# A builder writes a test file through an f-string, a concatenation or a path parameter

- **What.** `_py_paths` yields nothing for an f-string, a `+` concatenation or a path parameter. So `open(f'tests/guard/{name}.py','w')`, and a `save(path)` helper called with a test path, pass rule `builder-test-edit`.
- **Where.** `hooks/guard_frozen.py` `_py_paths`.
- **Decision.** `builders-cannot-edit-tests` (a builder never edits a test file).
- **Retire.** Closes when a row refuses each form, in `tests/guard/s20369-paths.py`.
