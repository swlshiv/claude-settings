# One pick for a refuter: a brief that drops an item names it (Dec 3)

Repo: swlshiv/claude-settings, read origin/main.

## Question
step:pick-names-each-drop. Incident (the lane worker's own, PR 4176, the hook text helper): the lane's pick said to drop one caller (local_time's --agent caller); the brief the lane wrote from that pick dropped all of step 4d. Round 1 review caught it. Rule `building-never-drop-item-silently` in the root CLAUDE.md ("Never drop an item without saying so") is marked unmechanized in lint/rule_mechanisms.json. The lane's prior-work search found no check and no PR.

## Options (the lane's words)
(a) Lane's lean: a brief check in the hooks/guard_merge.py `prior_work_named` pattern. A spawn brief whose text says drop, dropped, remove or delete must carry a `Drops:` line, and each item on it names one file:symbol. Gain: a code check at spawn time, which would have made the 4d drop visible in the brief. Lose: a brief that only mentions dropping something must still carry the line (a likely false alarm, and the regex needs care).
(b) A standing line in hooks/agent_brief.py COMMON telling every brief to name each item it drops, plus a test that the line is present. Gain: cheap, no false alarms. Lose: a written rule only, not a check.
Departs from: main has no check on dropped items in a brief; this adds (a) a guard or (b) a standing brief line.

## The session's lean
Unsure. Doubt about (a): the incident was a brief that dropped MORE than the pick said, without the word "drop" being the trigger of the harm; a brief that silently omits step 4d contains no trigger word at all, so the regex guard may not have fired on the real incident, while it fires on every builder brief that deletes a line of code ("remove", "delete" are everyday build words). Rules in the root CLAUDE.md: `building-guard-needs-incident` (a guard is built against a mistake Claude made; its false alarms must cost less than the harm) and `verification-cry-wolf-guard-is-spent`.

Judge: would (a) have caught the PR 4176 incident as it happened (read the incident if a record or note names it)? How often do spawn briefs on this repo say drop, remove or delete in ordinary work (sample real briefs if any are stored)? Is there a smaller or truer check, for example comparing the brief's step list against the pick's or plan's step list, or is (b) the honest size for one incident?
