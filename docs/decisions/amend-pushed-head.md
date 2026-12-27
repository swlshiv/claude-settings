# No amend of a merge commit or of a pushed commit

The guard refuses `git commit --amend` when HEAD is a merge commit or a remote-tracking ref holds it (rule `amend-pushed`, `hooks/guard_amend.py`). It holds in a worktree too. This session's scratchpad is left out.

**The mistake.** A hook refuses a commit, and the session then amends. HEAD is still the older commit, so the amend rewrites it. It rewrote main's merge commit on PR 5909 and put up an empty change (mail 9ae3084096e8), did the same in lane mail-to-a-role (mail 87dd792eae69), and rewrote a pushed commit on PR 5037.

**The route.** A new commit. An amend of a commit that no remote holds, and that is no merge, runs as before.

**Not covered.** An amend of an unpushed commit that is not this work's own, such as the one before a refused commit (steps `amend-after-refused-commit` and `amend-foreign-head`). An amend with nothing staged (step `amend-guard-merge-head`): the red-run remedy uses it to reword.

Owner: lane brief amend-pushed-head, 16:54 CST Dec 24, 2026 ("rnt u inultracode do it all").

Kind: process
Home: rule:shared-trees-no-destructive-git
