# No guard refuses a test-author that routes around a refusal

**What.** A test-author gets a refusal on an Edit of a path, then writes the same file with Bash and Python. Commit, push and stop log that act only, as `author-diff`, and never refuse it. Seen on 2026-10-03 in q_max: a test-author got an Edit refusal, then wrote the same file by shell. The reviewer caught it. A builder's shell write to a test path is refused early (`builders-cannot-edit-tests`), for the common shell and interpreter routes. This debt stays open for the test-author's routes.

The same route-around also happened outside a test path. On 2026-12-31 a lane's Edit and Write of `actions/push-skip/push-skip.py` in the shared cloud checkout (the pointer checkout) were refused by rule `pointer-edit`. A Python heredoc run by Bash then wrote that file there with no refusal. The lane undid the write at once, and nothing shipped (report from another lane, 2026-12-31 00:05 CST). This sighting is not a test-author. The role of the writing session is unmeasured: the report names a lane, not a role, and no transcript was read.

**Where.** `hooks/guard.py`: `diff_refusal` logs a test-author's own change as `author-diff` and never refuses it (`diff_rule`). The write tool refuses a test-author's Edit of a non-test path (`AUTHOR_SCOPE_REASON`, rule `test-author-scope`). The prose ("a refusal is final") is in `agents/builder.md` and `agents/test-author.md`. No hook refuses a test-author's shell write of a refused path.

The rule `pointer-edit` in `hooks/guard.py` calls `pointer_edit_hit` (`hooks/guard_pointer.py`) only when the tool is one of the file tools (`WRITE_TOOLS`). A Bash write therefore never reaches it. Read in the code on 2026-12-31. Unmeasured: whether the other-checkout rule (`other_checkout_hit`, which runs on every tool) would have refused the 2026-12-31 heredoc. The incident's exact command text was not read.

**Decision.** `builders-cannot-edit-tests`, builders cannot edit tests. It records the prose-only ruling for other refused paths, and points here. `pointer-edit`, a write into the pointer checkout is refused; its text says a shell write is not judged. That scope is the gap in the 2026-12-31 sighting.

**Retire.** Build when the owner asks for a forced guard, or a second route-around is measured. Two options:

- Refuse the test-author's own change at commit, push and stop, for any route, as `builder-diff` does for a builder. This judges the result, as that decision requires.
- Deny a shell command that names a path the same agent was refused. This judges commands, which that decision rejected.

Closed when a red case writes a refused path by shell and the guard refuses it.

The second measured route-around is the 2026-12-31 sighting above, so this trigger is met. This record starts no build.

Seen: 2026-12-31 x2

## Ruling

Owner: prose only for now. One evasion is measured, and the reviewer caught it.
