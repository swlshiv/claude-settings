The shared alarm for a dropped `pull_request` event (`actions/ci-alarm`, input `dropped-start`) commented on healthy pull requests. GitHub makes the `all-jobs-passed` check only when the jobs before it end, so a run still going looked like a run that never started. banchi met this in its own copy of the script.

- **The alarm stays silent while a `checks.yml` run of the head is going**, or when GitHub has not yet let it start (`action_required`). It reads the runs first and the check runs second, so a run that ends between the two reads is seen too.
- **A failed read gives `unknown`** and posts nothing.
- **A true drop is still flagged:** a ready pull request with no real `all-jobs-passed` run and no `checks.yml` run going gets one comment, as before.

No repo turns this input on today (read in the seven clones), so the fix is for the next one that does. The cost is one more read per ready, settled pull request.

**Tests:** 12 cases are red before and green after. The reviewer planted four faults, and each turned its named case red. Not measured: that GitHub reports a fork's run that may not start yet as `action_required`. That comes from GitHub's documentation.

It also deletes the note `dropped-start-fork-approval`, which this pays.

Rules checked: opt-in-ci-templates-composite — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
