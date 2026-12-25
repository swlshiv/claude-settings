# A reviewer's probe in a red-run copy is refused

- **What.** `agents/reviewer.md` tells a reviewer to put a probe or a mutant in a red-run copy. Rule `readonly-shell-write` allows a read-only agent to write only in its session's scratchpad. So it refused two reviewers on 2026-12-24 that wrote a file by a relative path inside a red-run copy. Workaround: write the changed file in the scratchpad.
- **Where.** `hooks/guard_readonly.py` (rule `readonly-shell-write`) and `agents/reviewer.md`.
- **Decision.** `guard-guards-mistakes-only` (guards stop the mistakes Claude makes in normal work).
- **Retire.** A write by a relative path inside `red-run <ref> -- bash -c '...'` passes the rule, and a write outside the copy is still refused, with a case for each in `hooks/test_guard.py`. Or the reviewer text no longer names the copy as the place for a mutant.

Seen: 2026-12-24 x2
