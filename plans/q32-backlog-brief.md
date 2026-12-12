# Brief: main push-run backlog (Sim Manager, 12:12 CST 2026-11-25)

Owner 12:11 CST: "surf the web + ask a blind agent, i imagine the real answer is if the backlogs getting long then it's time to like skip every other run or every two of three runs etc like only "x" number of prs can be queued something like that?"

Situation in shivinate7/claude-settings: every merge to main starts a push run of checks.yml. Runners are scarce; push runs on main back up for hours. Branch `stable` moves only to a main commit whose push run is green; every session's tools, the merge tool included, run from stable. A cancelled push run reads UNKNOWN and the merge tool refuses on UNKNOWN (actions/ci-alarm/clear_rule.py; decision no-merge-onto-red-main). Decision test-strategy-reset line 28: "Push and manual runs finish". checks.yml:22-24 warns a concurrency group risks a merged commit with no verdict. Rule roles-each-layer-proves-once: main's run after a merge skips when a passing PR run proved that tree.

Decide: should main skip superseded push runs once a backlog forms, and how (concurrency group, cap of N queued, every-other); what must change in clear_rule.py and the stable mover so a skipped superseded run does not read UNKNOWN; what proves each commit; whether more runners is still needed. Read only. Cite path:line and sources.
