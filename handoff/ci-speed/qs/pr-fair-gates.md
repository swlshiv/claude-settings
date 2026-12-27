Five faults of the shared compliance checks, found by the passes over banchi and mailaudit on Dec 25, 2026. Each one failed a repo that did it right, or gave advice that no honest edit could follow.

- **The checks run from an installed copy.** `~/.claude/lint/compliance_probes.py` and `~/.claude/skills/ci-hygiene/pick_check.py` read "unknown" or crashed, because an installed copy lacks files they need. They now run the same file of the claude-settings clone, with the same arguments and exit code. With no clone to find, one line says so.
- **`queue-ready` reads a gate inside a job.** An output that a queue run never writes is read as empty. A gate step that writes one value from `env:` is judged by that value. An upload, a download, a cache or a setup step proves nothing, so a skipped one no longer counts. A step that only a hand-started run can run passes. What stays unknown names the job, the step, its `if:` and the one edit that clears it.
- **`draft-skip` and `merge.readyChecks` no longer pull against each other.** A step that the ready pass reads from the draft run may run on a draft. A macOS job stays a gap.
- **`hookpaths` advises a form that works in a worktree.** New shared script `skills/compliance-check/run-hook.sh`, taken from banchi: it runs the hook of the checkout that the current folder is in.

## Test plan

- Red before and green after: `lint/test_compliance_probes.py` (classes ChildCi, ChildCiSharedChecks, HookPaths, InstalledCopy and those beside them) and `skills/ci-hygiene/tests/test_test_pick_check.py` InstalledCopy, with wrong-pass controls: a gate that is false or unread on a queue run, a value written twice, a hand-started input that a caller can set.
- On the six child repos, base against head: mailaudit's `ci` group goes from unknown to in shape. banchi's `queue-ready` passes and its `draft-skip` gap goes. In degen, home, ios-adblock and q_max each `queue-ready` line keeps its grade and now names the step, its `if:` and the edit. `hookpaths` and `lag` do not change.

Rules checked: strict-run — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
