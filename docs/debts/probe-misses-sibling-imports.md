# The shared-names probe cannot see sibling imports

**What.** Case (h), "local_time's prompt path loads no guard-family module", misses the modules that `local_time` loads. Its probe runs `local_time.py` through `runpy.run_path` from the repo root. That does not put `hooks/` on `sys.path`, so the probe cannot see sibling imports such as `mail`, `override` and `shared_names`. A `guard_core` mutant in `local_time` passed instead of going red. With `hooks/` on `sys.path`, as a real hook run has it, the prompt path loads `guard_core`, `git_reads`, `mail` and `_transcript` for every prompt kind. So a fixed probe alone would turn case (h) red on product code. Claude is likely to hit this: any hook change can walk into the blind spot. Source: the test-author's and fix-check reviewer's reads on pull request 4194 (Dec 3, 2026), the lane whose Windows run failed case (h). Filed as a pick by Sim Manager at 02:42 CST Dec 3, not an owner ruling.

**Where.** `hooks/test_shared_names.py`: the `PROBE` string and `case_local_time_loads_no_guard_module`. The product side is the prompt path of `hooks/local_time.py`.

**Decision.** `config-watch-fast-exit` (its "One shared module" bullet: `shared_names` uses the standard library only, so `local_time` reads it without loading the guard).

**Retire.** Closed when a case in `hooks/test_shared_names.py` runs the probe with `hooks/` on `sys.path`, as a real hook run does, and passes. That case is red on current code: the prompt path loads `guard_core`, `git_reads`, `mail` and `_transcript` for every prompt kind. It passes only when the prompt path of `hooks/local_time.py` loads none of them. The probe fix and that product fix land together. Under the fixed probe, a `guard_core` mutant in `local_time` goes red.
