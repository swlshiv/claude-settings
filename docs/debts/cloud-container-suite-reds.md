# Guard cases are red in a cloud session with nothing wrong

**What.** Some cases of `hooks/test_guard.py` fail in a cloud session and pass in the merge queue's run. A lane meets them when it runs one family. Two causes are measured:

- **The session's own variables reach the tests.** Family `page-item-design` had 27 red cases with the session's `CLAUDE*` and `CCR*` variables. Without them it had none: 23 passed and four printed SKIP. The refusal that shows it is `page-writer-only`.
- **The container differs from a GitHub runner.** Four cases are red on main's own code too, also without the variables. Three need a file that cannot be read or written, but the session runs as root, and root ignores file modes. Two of them are the prior-work cases "when its transcript cannot be opened". The third is the compaction-audit hold case "an audit agent silent for 11 minutes", which needs a flag that cannot be written. One is the two-worktrees case "a linked worktree whose gitdir file is relative to its admin folder", with git 2.43.0. Why that git fails it is not known.

**Where.** `hooks/test_guard.py` (it drops no session variable), `tests/guard/s40805-role-model.py` (`write_pw_transcripts`), and the two-worktrees list cases.

**Decision.** `lanes-run-no-full-ci-job`: a session never runs the whole suite here, and the merge queue's run is the proof. Until this is fixed, run a family with those variables removed.

**Retire.** Not built. It closes when the suite drops the session's variables before a case runs, and the four cases pass or print a SKIP row in a cloud session. No runnable test file exists yet.

Seen: 2026-12-24 x1
