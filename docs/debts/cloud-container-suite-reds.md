# A full guard suite run is red in a cloud session with nothing wrong

**What.** A full run of `hooks/test_guard.py` in a cloud session fails cases that pass in the merge queue's run. On 2026-12-24 one run had 41 red cases when it was stopped. Two causes are measured:

- **The session's own variables reach the tests.** Family `page-item-design` had 27 red cases with the session's `CLAUDE*` and `CCR*` variables, and none without them. The refusal that shows it is `page-writer-only`.
- **The container differs from a GitHub runner.** Three cases are red on main's own code too, also without the variables. Two are the prior-work cases "when its transcript cannot be opened": the session runs as root, and root reads a file that has mode 0. One is the two-worktrees case "a linked worktree whose gitdir file is relative to its admin folder", with git 2.43.0. Why that git fails it is not known.

A lane that must run the suite before it queues a pull request meets this each time.

**Where.** `hooks/test_guard.py` (it drops no session variable), `tests/guard/s40805-role-model.py` (`write_pw_transcripts`), and the two-worktrees list cases.

**Decision.** None. Until it is fixed, run the suite with those variables removed. A red case counts as the container's only when it is red on main in the same container too.

**Retire.** Not built. It closes when the suite drops the session's variables before a case runs, and the three cases pass or print a SKIP row in a cloud session. No runnable test file exists yet.

Seen: 2026-12-24 x1
