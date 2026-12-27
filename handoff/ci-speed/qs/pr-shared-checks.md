The strict check of a child repo asked only that its workflows name each shared check. So a repo read as in compliance while the check was switched off, narrowed, or in a workflow that never starts.

- **It must start.** A shared check counts only in a job that `all-jobs-passed` needs, and that runs on each push to a ready pull request and in the merge queue, where the repo has one.
- **It must run whole.** A code-check with no `base` skips two of its checks and stays green. `fail: false`, `scope: all`, a flag in zizmor's `paths`, or an `exclude` of the repo's own files narrow a check too. Which input may take which value stands in one new list, `actions/shared-check-inputs.json`, and a test keeps it equal to the actions.
- **Each miss names the job, the step and the one edit that clears it.** What cannot be read says unknown, never pass.
- **A private repo whose CI is off on purpose gets no new miss.** Its calls are judged on what they name; that it waits is said once, as before.

Run on the six child repos, before and after: only one line changed, q_max's pass text. No new miss and no new unknown.

The owner's grant of 14:57 CST Dec 26, 2026 for the list of uncovered rules has its home in decision strict-run. This is holes 32 and 33 of that list.

**Limit, in note shared-check-file-excludes:** a `base` that a shallow checkout does not hold skips the same checks; the item does not read the checkout's depth.

**Tests:** each breach is red before and green after, with controls for a called workflow, a matrix job, a job skipped on drafts and vendored files.

Rules checked: strict-run — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
