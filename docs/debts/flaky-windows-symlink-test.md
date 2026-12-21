# A symlink test in the merge suite can eject any pull request

**What.** `ProseJudge.test_a_symlinked_backing_file_is_not_read_into_the_prompt` runs only when the runner allows `os.symlink`. Then git checks the link out as a plain file (core.symlinks false), so the test fails. A queue run that hits it ejects the pull request, even when the change is not at fault.

**Where.** `merge/test_merge_prose_judge.py`, the class `ProseJudge`. The cause is `read_backing` in the merge tool, which reads the link's target, not the tree mode.

**Decision.** `none`.

**Retire.** `read_backing` reads the tree mode (120000) with `git ls-tree`, or the test also skips when git cannot check out a symlink. The case is `merge/test_merge_prose_judge.py::ProseJudge.test_a_symlinked_backing_file_is_not_read_into_the_prompt`.

Seen: 2026-12-12 x1
