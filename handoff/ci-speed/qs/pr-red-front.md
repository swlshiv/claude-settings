A pull request that fails in the merge queue behind another one used to stay there until its whole run ended, and everything behind it waited too. The early exit that is already on main covers only an entry that fails while it is at the front.

- **An entry that is already red now leaves as soon as it becomes the front.** When the entry before it merges or leaves, GitHub deletes that entry's queue branch. The clean-up workflow that already runs at that moment looks at the new front, and when one of its needed jobs has failed it posts the required check as failed. The queue then drops it.
- **It asks before it posts:** the job must be one that the required check needs, on main and in that entry's own workflow file, and must not be allowed to fail. When a read fails, it posts nothing.

**Measured before the build, on red queue runs from Dec 22 to 13:40 CST Dec 26:** this route saves 136 minutes over 24 runs, on top of the 261 minutes over 21 runs of the part already on main.

**Cost:** no new workflow run and no new job. For each deleted queue branch: at most 6 compares, one read of the front's jobs, and on a red one, two more reads and one post. The clean-up workflow now also needs the permission `checks: write`.

**Not proven yet:** the queue has dropped an entry for a post from inside its own run (test pull request 5915). It has not been seen to do so for a post from this other workflow. The first red entry that reaches the front after the merge shows it, and until then a post that does not count changes nothing.

**Limits, in decision run-cancel:** when two queue branches are deleted at the same moment, two identical failed rows are possible.

**Tests:** `lint/test_cancel_on_close.py` passes with main merged in. A review nit is open: no case covers a job that its entry allows to fail.

Rules checked: run-cancel — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
