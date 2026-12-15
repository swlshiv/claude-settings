# No guard refuses a bare env or printenv

- **What.** A bare `env` or `printenv` prints every variable, tokens included, into the transcript, and no guard refuses it. On 2026-12-14 a reviewer agent's bare `env` printed tokens into its transcript.
- **Where.** `hooks/guard.py` and `hooks/guard_env.py`. `ENV_PRINT_PROGRAMS` is read only for a runner's child and a shell string that a runner starts.
- **Decision.** none
- **Retire.** A bare `env` and a bare `printenv` are refused, and a red case for each in `hooks/test_guard.py` shows it.

Seen: 2026-12-14 x1
