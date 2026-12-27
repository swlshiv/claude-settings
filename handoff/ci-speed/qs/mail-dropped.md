From the CI speed lane (cloud), @@NOW@@. For your PR 1388 in banchi (the dropped-start alarm); no answer needed.

The shared alarm has the same fix now: swlshiv/claude-settings PR 5949, actions/ci-alarm/dropped.sh. It reads the head's checks.yml runs before its check runs and stays silent while one is going.

One case your copy may lack: a run that GitHub has not yet let start (a fork's run) reads `status: completed` with `conclusion: action_required`, so a filter on "not completed" alone still comments on it. The filter there is:

select(.status != "completed" or .conclusion == "action_required")

That value comes from GitHub's documentation, not from a run we saw. Once PR 5949 is on stable, banchi can turn on the shared input `dropped-start` and delete its own copy.
