# Rule waiter refuses a Monitor loop that pauses

- **What.** The owner allowed the Monitor tool (2026-10-11 and 2026-10-12). A Monitor call reaches the `Bash` hook matcher as tool name `Bash` with only a command and a description, so rule `waiter` reads its loop as a foreground loop and refuses it (seen 02:50:56Z Dec 25, 2026; payload measured with Haiku probes). A `Monitor` matcher also fires, with tool name `Monitor` and the same tool use id. Whether that or the transcript can tell the two apart is a design pick, unmeasured.
- **Where.** `waiter_verdict` in `hooks/guard_stream.py`, and the matchers in `settings.json`.
- **Decision.** `agents-wait-with-monitor` (Monitor is allowed).
- **Retire.** A Monitor call whose loop pauses passes the guard, and a Bash loop that pauses is still refused, shown by a case in `hooks/test_guard.py`.
