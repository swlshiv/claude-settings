# The load brake reads test words in data

**What.** Status: open. The load brake sends a shell call to the compile queue when its text names a test command, even when those words sit in data. On 2026-12-23 it sent four acts that run no test to the queue, because their text held `npm test` or `npx jest`: two edit scripts, an in-process probe with the words in its data, and a heredoc that wrote a file. On 2026-12-24, in one cloud session, it did the same six times: four handoff edits, one brief that a heredoc wrote, and one reviewer's case file.

**Where.** `hooks/guard_load_brake.py`, `queue_required_hit` and `_shell_segments`, which read each shell call through `strip_heredoc_bodies` in `hooks/guard_core.py`. In that default reading, a heredoc body is kept only when the command runs an interpreter on it, or a later segment runs the file the heredoc writes. Every other body is dropped, including the body of a `cat > n.md <<EOF` writer, so the words in it are not read.

**Decision.** `machine-load-brake`, the machine-load brake.

**Retire.** No test shows the close yet. A builder writes one: a call that only writes such text passes both guards (the load brake and `fg-bash-while-bg`), and a call that runs a suite is still refused. Name the test file here when it exists.

Seen: 2026-12-24 x7
