# The SendMessage join can end before its call registers

`hooks/sendmessage_state.py` counts a join timeout as a judge failure only for a call already in `decision_watch.IN_FLIGHT`. The worker thread registers after its import. If the join's time left is 0 or less, the join can end first, and no alert prints.

The current `hooks/limits.json` rows make the call time out before the join, so this path is not reached today. Found by review round 1 of the shared judge-failure alert (decision `judge-fail-alert`).
