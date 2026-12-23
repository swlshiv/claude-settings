# Two guards refuse an agent's write to its own `s\<n>` scratchpad

**What.** The read-only shell guard refuses a reviewer's write into its own session scratchpad. The test-author's scope guard refuses the same write as "another session's scratchpad". Both guards accept a scratchpad as the session's own only when the folder above `scratchpad` equals the hook payload's `session_id`, a UUID. Since about 2026-12-08 the app makes scratchpads at `%TEMP%\claude\s\<12-digit number>\scratchpad`, with no UUID in the path. The old layout `claude\<hash>\<UUID>\scratchpad` still matches. On the first PC checked, 688 such `s\<n>` folders exist (2026-12-08 to 2026-12-21), beside 173 old ones.

**Where.**
- `hooks/guard_shared_tree.py`, `session_scratchpad_root` and `_scratchpad_shapes`: the one home of the test.
- `hooks/guard_readonly.py`, `readonly_write_hit` (rule `readonly-shell-write`): refuses the reviewer's write.
- `hooks/guard_paths.py`, `role_write_hit`: `under_session_scratchpad` fails, then `in_any_session_scratchpad` matches the `s\<n>` shape, so the test-author's write is refused. Owner ruling 2026-10-13 lets the test-author write its own scratchpad.
- `hooks/guard_scratchpad_owner.py` reads the same test.

Path forms are not the cause: `/c/...`, 8.3 short names, drive case and mixed slashes all pass once the id matches.

**Decision.** `agent-tree-scratch` (the write refusal points an agent to the session scratchpad) and `scratchpad-owner` (every agent of a session shares that scratchpad, keyed by session).

**Fix.** The tool-call hook payload carries `scratchpad_dir`, the session's real scratchpad path (probe, Haiku `claude -p`, 2026-12-21). The guard reads it as this session's own scratchpad, beside the UUID match. Another session's scratchpad stays refused.

**Fixed.** PR 5221 landed the `scratchpad_dir` read. A subagent's tool-call payload carries the parent's `session_id` and the same `scratchpad_dir` (probe, Haiku `claude -p`, 2026-12-21), so the reviewer and the test-author are covered. The `scratchpad-owner` family pins the `s\<n>` layout.

**Retire.** The scratchpad-owner family passes: `hooks/test_scratchpad_owner.py`. It holds the `s\<n>` case. The `readonly-shell-write` and `paths` families hold the reviewer and test-author cases, and CI runs them.

Seen: 2026-12-12 x1, 2026-12-21 x1 (q_max session)
