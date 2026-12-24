## Summary

The Stop report guard told a lane by the session tag `cs-build:lane`. Session tags are being retired everywhere (roadmap step `session-tags-retired-readers-rest`; owner, 16:04 CST Dec 12, 2026: "I said everywhere"), so a lane with no tag got none of its lane checks.

The guard now reads two facts, and no tag:

- **Lane.** The checkout is on a `lane/` branch, in any repo. A detached HEAD, no checkout or a failed read is not a lane.
- **Parent.** The parent id comes from the session's own newest `get_session` record, with or without tags. It is an address only.

What changes for a session:

- A pick in Input Needed that was sent to the parent passes on any branch.
- An unsent pick on a `lane/` branch with a parent gets the lane text. Every other session gets the page-writer text; so does a lane with no parent, or one that holds `lease/triage`.
- A lane that holds `lease/triage` is judged as the page writer from the start. Before, its send to the writer passed with no check of the chat form, and a send that failed passed too.
- The review-record check runs in every lane, with or without a parent. It ran only in a tagged lane or a session with a parent, so a session with a parent on another branch no longer gets it.
- A consultant needs no exemption, because no tag is read.

Cost: at most one git start per Stop, and none in a turn where no check asks.

It also files two debts: a commit from a message file, pushed in the same call, skips the Case read of the push guard; and a help flag runs the whole guard suite.

It holds the commits of #5690 (the guards read a lane start by its brief line), #5672 (a second lane on one step is caught by leases and start calls) and #5594 (the archive guard judges an untagged session by its work), and merges after them.

Session: https://claude.ai/code/session_01CTP6d6JHompqmqqNEe4hCR

## Test plan

- The report guard files for reviews, page writer, route, stamps and remedies pass, and so do the three changed classes of `lint/test_report_guard.py`.
- The rest of `lint/test_report_guard.py` and `lint/test_report_guard_cannot.py` was not run locally. This run proves them.

Rules checked: agent-model-cap — no change
Rules checked: cant-claim-needs-probe — no change
Rules checked: plan-refuter — no change
Rules checked: questions-go-to-owner — no change
Rules checked: session-tiers — no change

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01CTP6d6JHompqmqqNEe4hCR
