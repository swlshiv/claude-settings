# Strict reads no conflict marker in a child's files

- **What.** The rule: No tracked file holds git conflict markers. A breach that passes today: A merged README or config that still holds `<<<<<<< HEAD`, `=======`, `>>>>>>>`.
- **Where.** decision commit-refuses-conflict-markers; skipped as a session-command guard.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** In lint/compliance_probes.py, call `_diff_check(root, [<empty tree>, "HEAD"])`, then `_kinds_of(done, root, "HEAD")` and `_triplet_file`, all in hooks/guard_merge.py. Only a full triplet in one file is a gap. A git call that did not run is unknown: `_marker_findings` returns {} there, so do not call it. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: C12
