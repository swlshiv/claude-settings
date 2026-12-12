# Refuter: draft wait and new-file checks (returned 12:06 CST, word for word)

**Verdict: revise.** Neither lean is wrong in direction, but each needs changes before a lane builds it.

**Extra part, named first:** the "Incident" section sits outside the questions, options and leans. I judged the picks without it. The options name PR 4194 (the stdout-cut lane's PR) themselves, so nothing was lost.

## Pick 1: step:ci-wait-opens-on-draft-push (lean: option a)

**Premises**
- **Holds:** the Stop check reads only the session's transcript for CI events. Source: `hooks/stall_watch.py`, docstring lines 99-117, and the `ci_events` and `scan_jobs` functions. It reads agent transcripts only to measure how long an agent has been quiet. Whether 4194's push came from a builder agent is unknown; the ledger line for 4194 does not say.
- **Holds, with one gap:** the decision says the block reads the transcript only (`docs/decisions/ci-wait-reads-run-status.md`, the "Enforced" bullet). But the cancel line in the same decision already makes one bounded `gh api` read at Stop (2 s, `PR_STATE_TIMEOUT`). So "needs a GitHub read" is not a hard bar against option b. It is a cost-line change.
- **Fails, minor:** "main opens a wait only on gh pr ready." An MCP `update_pull_request` call with draft false also opens one (`stall_watch.py:100-101`). The Departs-from line should name both.
- **Fails as stated:** "(b) would false-block archive pushes and record-branch pushes." Option b keys on a branch with an open draft PR. Archive and record branches have no PR, so b would not block them. The false block on every normal draft push holds.
- **Unknown:** "(a) catches this incident." It needs the 07:04 read to parse as running. It also needs no check-in of any kind after 07:04. The decision counts any check-in, even one set for another errand, as covering the wait. Neither was verified from a transcript.

**Gaps in option a, each one an act the step needs**
1. **Closers.** The lean says what opens the wait, not what closes it: a later read that shows the run completed, a ready call, a merge, or a return to draft.
2. **Which PR.** `gh api check-runs` reads by commit and `gh run view` reads by run id. Neither ties to a PR number, so a merge of N cannot close the wait.
3. **Output formats.** Three commands print three formats. For example, `gh pr checks` prints "pending", not "in_progress". The `CI_KEYS` prefilter (`stall_watch.py:1089`) needs new keys, and the cost test may need to be re-pinned. "Keeps the cost line" is not yet shown.
4. **False blocks.** A coordinator, batch runner or reviewer that reads another lane's run, or main's run, gets blocked. Per rule `verification-cry-wolf-guard-is-spent`, a guard that fires when nothing is wrong teaches readers to ignore it.
5. **Records.** The decision text, the stall_watch docstring and the step slug ("on-draft-push") all need rewriting.

**Simpler or tighter route:** open the wait only for a running-status read on a PR this session opened (`gh pr create` or MCP `create_pull_request` in its own transcript). It stays transcript-only. It gives closers a PR number and removes most false blocks. It gives up waits on PRs the session did not open.

**Unknown:** whether a slot ask must wait for the draft run at all. A draft run skips `scope` and every job that needs it (`checks.yml:113-117`). If the draft run does not gate the slot ask, the lane can ask right after the push, and no new guard is needed.

## Pick 2: step:new-file-checks-before-slot (lean: option b)

**Premises**
- **Holds:** `merge.readyChecks` in `.github/stamp.json` is the one home for ready checks (`merge/merge.py:14`, `run_ready_checks` at line 6063). PR 4203 (time-pinned check in the ready pass, commit `ec55e69a4e`) added its check there.
- **Holds:** owner Question 16 (how much local checking before a ready mark) is open. Sources: `docs/debts/ready-run-suites-gated.md:7`, and the ledger's `handoff/sim-manager-inbox-windows.md:557`.
- **Mostly holds:** Question 44 (a Linux leg in the draft run, then the ready mark reads the draft run) is asked and unanswered (ledger `claude-settings-gripes-owner-decisions.md:821`). It would cover Question 16, but no record says the owner tied the two.
- **Fails:** "(a) presumes a ruling he has not given." PR 4203 merged at 06:11 CST Dec 3 and added a ready check while Question 16 was open. The Sim Manager also made a 30 s suite a pre-pass check for every lane (inbox line 788). The bar so far has been the cost of the check, not the ruling.
- **Unmeasured:** the 790 s figure is one Windows run. The CI time on Linux is unknown.

**Simpler route, which changes the acts.** The 4194 red came from one check: the STE lint action fixture suite imports `hooks/hook_text.py` and `hooks/limits.py`, which `LINT_FILES` in `bin/ste-changed` omits (ledger `claude-settings-open-work.md:80`). That check is an AST walk of the linter's imports in `actions/ste-lint/test_action.py:1226-1263`. It takes milliseconds. Option a runs a 1975-line suite (about 13 min) to get that 40-line check. Two better forms:
- **Fix the cause:** have `bin/ste-changed` build the import part of `LINT_FILES` from that import walk, so the omission cannot happen. This changes a check's verdict, so it needs a review.
- **Bandaid:** move the walk into a cheap lint step that is already in readyChecks. Seconds of cost, inside the PR 4203 precedent, with no readyChecks entry added.

Either one beats option b. Option b is a written rule that covers one lane worker only, and other lanes hit the same class.

**Gap in option a:** readyChecks has no gate by file list. It honours only CI's own scope skip (`merge.py:6022`, `step_skip`), and CI gates this step on `code` or `doc_any` (`checks.yml:495-497`), not on `LINT_FILES`. "Only when the diff touches LINT_FILES" means new code in `merge.py`, not a one-line config entry.

## Acts to change
1. **Pick 1:** keep option a, but add the closers, scope it to PRs the session opened, name the MCP ready route, and rewrite the decision text and the step slug. Settle first whether the draft run gates the slot ask at all.
2. **Pick 2:** replace both options with the cheap import check, either built from the import walk or moved into an existing readyChecks step. Send only the 13-minute full suite on to the owner, under Question 16 and Question 44.

Files: `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\stall_watch.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\ci-wait-reads-run-status.md`, `C:\Users\ShivamSemwal\Clones\claude-settings\actions\ste-lint\test_action.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\bin\ste-changed`, `C:\Users\ShivamSemwal\Clones\claude-settings\.github\stamp.json`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\debts\ready-run-suites-gated.md`, `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\claude-settings-open-work.md`
