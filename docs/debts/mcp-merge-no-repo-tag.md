# A merge through the MCP tool checks no lane or lease proof

**What.** `mcp__github__merge_pull_request` has one merge test, the `MERGE_TOOLS` clause in `judge` (read `hooks/guard.py` `judge`). It passes only when `merge_check` reads the head green (read `hooks/guard_merge.py` `merge_check`). It has no lane or lease check: `judge` calls `judge_shell` only for `SHELL_TOOLS` (read `hooks/guard_core.py` `SHELL_TOOLS`), and `judge_shell` (read `hooks/guard.py` `judge_shell`) runs `repo_proof_hit` and `role_proof_hit`. So a cloud session that proves no lane and holds no lease can merge through the MCP tool, though `merge N --confirm` is refused on the Bash route (read `hooks/guard_merge.py` `repo_proof_hit`, where neither a lane branch nor a lease proves the session).

**Where.** `hooks/guard.py`, the `MERGE_TOOLS` clause (`merge_check`), beside `repo_proof_hit` in `hooks/guard_merge.py`.

**Decision.** The decision `merge-confirm-repo`: a cloud merge confirm acts only from a checkout that proves the session: a lane branch or a lease holder, never a record's tags.

**Retire.** In a cloud session, the MCP merge tool is denied for a merge whose checkout proves neither a lane nor a lease holder, as the Bash route is denied (read `hooks/guard_merge.py` `repo_proof_hit`). A case in `tests/guard/s29942-merge.py` `REPO_RULE` must show both: a session with no lease, denied, and a session that holds one, allowed.
