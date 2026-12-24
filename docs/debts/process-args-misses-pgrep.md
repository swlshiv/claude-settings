# A `pgrep -fl` got past `process-args`

- **What.** On 2026-12-23 an agent ran `pgrep -fl`. Another session's command line, which held a token, landed in the agent's transcript. The guard rule `process-args` did not stop it. Its `pgrep` judge reads `-fl` and `-f -l` as refused (read in the code on origin/stable at 17fa9b7d818), so the command took a route the guard does not read, or ran where the guard was not on. Which is unknown.
- **Where.** The `process-args` rule, `_segment_hit` and `_pgrep_prints_args` in `hooks/guard_argv.py`.
- **Decision.** `process-args-guard` (the guard refuses a command that prints other processes' full arguments).
- **Retire.** The route is found and refused, with a case for it in `hooks/test_guard.py`, which passes.

Seen: 2026-12-23 x1
