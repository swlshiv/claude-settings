# The shared-names probe cannot see sibling imports

**What.** The check named "local_time's prompt path loads no guard-family module" misses the modules that `local_time` loads. Its probe runs `local_time.py` through `runpy.run_path` from the repo root. That does not put `hooks/` on `sys.path`, so the probe cannot see sibling imports such as `mail`, `override` and `shared_names`. A `guard_core` mutant in `local_time` passed instead of going red. With `hooks/` on `sys.path`, as a real hook run has it, the prompt path loads `guard_core`, `git_reads`, `mail` and `_transcript` for every prompt kind. So a probe fix alone turns the check red on product code. Source: the test-author's and the fix-check reviewer's reads on pull request 4194, Dec 3, 2026. Filed as a pick by Sim Manager at 02:42 CST Dec 3, not an owner ruling.

**Where.** `hooks/test_shared_names.py`: the `PROBE` string and `case_local_time_loads_no_guard_module`. The product side is the prompt path of `hooks/local_time.py`.

**Decision.** none

**Retire.** Closed when the probe puts `hooks/` on `sys.path`, as a real hook run does, and the prompt path of `hooks/local_time.py` loads no guard-family module. Both changes land together. `hooks/test_shared_names.py` then shows it closed: the case stays green, and a `guard_core` mutant in `local_time` goes red.
