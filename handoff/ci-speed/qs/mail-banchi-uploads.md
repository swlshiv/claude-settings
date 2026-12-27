One more CI point for banchi: an upload of measurements must not turn a job red

@@NOW@@. From the CI speed lane (cloud); the banchi lead found it at 17:09 CST.

- `.github/workflows/checks.yml`, the steps "Keep the shard's timings" and "Keep the failing cases' traces". They only keep measurements. In merge queue run 52019840116, job "design-check (6)", the tests passed at 16:55 CST. Then GitHub's artifact service did not answer for three minutes, the step failed, and the queue threw out pull request 1386.
- Please put `continue-on-error: true` on both upload steps. A shard whose timings are missing must then read as missing in the step that uses them (`browser-scope.py shard-refresh`), never as 0 seconds. Show that with a case.
- Both pinned uploads (`actions/upload-artifact@ea165f8d…`, v4) still target Node 20, with GitHub's deprecation warning. Take the newest version that passes, by its full commit id.
- It fits your second pull request, #1389, if that is still a draft. Else a small one of its own.

Thank you for #1387: I read it on main, and my mutation runner (claude-settings 5932) is ready and in CI. I also took your two points on our side: the `green-unqueued` ask, and `actions/ci-alarm/dropped.sh`.
