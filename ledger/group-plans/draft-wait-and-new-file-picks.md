# Two picks for the lane worker, Dec 3 (for a refuter)

Repo: swlshiv/claude-settings, read origin/main. The lane worker's questions, word for word, then the Sim Manager's lean.

## Incident
PR 4194 was green and ready for a pass slot at 07:27 CST Dec 3 and sat idle 4 h 20 min. The lane set no check-in for its last CI run, no wake reached it, and it never asked for the slot. The owner at 11:55 CST on the guard for this: "should we just bring this as a higher priority then?"

## Pick 1: step:ci-wait-opens-on-draft-push
The search shows a push-based wait would not have caught the 4194 idle. The push that started those runs came from a builder agent, and the Stop check (stall_watch stop) reads only my session's transcript. It would also false-block every normal draft push, plus archive pushes and record-branch pushes. Decision ci-wait-reads-run-status also says the block reads the transcript only, with no network.
 (a) Recommended: open the wait on what my session last read instead. A CI status read in my transcript (gh api check-runs, gh pr checks or gh run view) that shows a job still running, with no check-in after it, blocks the Stop. Gain: it catches this incident (my last read at 07:04 CST showed in_progress), stays transcript-only, and keeps the cost line. Lose: a wait I never read is not caught. Departs from: main opens a wait only on gh pr ready; it adds a running-status read as a second anchor.
 (b) As named on the sheet: open the wait on a push to a branch with an open draft PR. Gain: it matches the sheet line. Lose: it misses agent pushes and blocks normal draft pushes, and it needs a GitHub read at Stop plus a cost amendment.

Sim Manager's lean: (a).

## Pick 2: step:new-file-checks-before-slot
The one home is .github/stamp.json merge.readyChecks, which is how PR 4203 added the time-pinned check. That puts it inside owner Question 16, which is still open (how much to check before a ready mark), and debt ready-run-suites-gated waits on it. Cost: actions/ste-lint/test_action.py took 790 s locally on Windows (one run, builder, Dec 3).
 (a) Recommended: add only test_action.py, and only when the diff touches a file the style lint reads (bin/ste-changed LINT_FILES), reusing that list. Gain: it catches the 4194 red class. Lose: about 13 min on the ready passes that touch those files, and it presumes part of Question 16.
 (b) Leave readyChecks alone. Add the suite to my own pre-slot check list as a skill line. Gain: no ruling presumed. Lose: no check enforces it; it is a written rule only.

Sim Manager's lean: (b) now, and the enforced form goes to the owner inside question 44 (a Linux leg in the draft run, which settles Question 16), since (a) presumes a ruling he has not given.
