# Refuter verdict on the head-read time blind plan (question 65) (returned 11:07 CST, word for word)

**Verdict: revise.** The plan answers the owner's question, and its pick still stands: keep PR 4180 (the one head read) and PR 4210 (the derived budget), and ask the owner to confirm 65a. But four of its claims fail as written, and they need fixing before the plan goes to the owner.

**Extra parts:** none. The record holds only the brief and the plan, word for word.

**Done**

OTHER: I refuted the plan in `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\head-read-time-blind-plan.md`. I read the code on `origin/ready-budget-derived-2` unless main is named.

Premises that hold, each checked in the code:
- Main's budget is 50 s (main `hooks/guard_merge.py:480`). The guard hook's kill is 600 s (`settings.json:288`).
- PR 4210 gives the whole call 600 − 1.215 s. The 10 s hold-back is at `:481`.
- A head read refuses when under 1 s is left (`:2931`), and the read runs only inside the time left (`:2934`). So the reserve does not decide whether a push gets through, and the plan is right on that.
- Main capped the head read at 20 s (main `:2627`, `:2844`).
- No guard carries `onFailure`, and a test pins that (`hooks/test_wrappers.py:123-129`).
- The 2026-10-12 incident, where `onFailure: "block"` refused every call, is real (main `docs/debts/notes.md:469`).
- The merge tool's own ready mark sends nothing (`merge/merge.py:2320-2324`).
- A parallel head read breaks ruling 63b, one head read taken after the agent scan (`docs/decisions/ready-mcp-mark-guard.md:18`).

Premises that fail:
1. **"Those 3 seconds ... in practice never get used."** This sits in the direct answer to the owner. The plan's own Unknown list says the number of agent files and the time of one 4 MB read are both unmeasured. The sentence should say "unmeasured".
2. **"The hook does not get killed mid-work"** is stated with no conditions. It fails in two cases:
   - Any session started before move 1 keeps the 60 s kill (`docs/decisions/guard-hooks-fail-closed.md:10`, ruling 64c). With a budget of about 599 s, a read in that session that runs past 60 s is killed and the call is let through. On main, the 20 s cap meant the read refused well inside 60 s. The owner accepted this loss, but the claim and the cost column of the "raise the budget" row must say so.
   - "The reserve absorbs the last file's overrun" rests on the 4 MB read time, which nobody has measured.
3. **"Raise the kill: any app maximum is unread; only evidence is the limits row."** Part of the answer is in the repo:
   - `settings.json:448` sets `timeout: 3600` on the `ci_wake.py` hook, under PostToolUse with `asyncRewake`. Our code counts on a 3300 s run (`hooks/ci_wake.py:57`, `docs/decisions/ci-wait-reads-run-status.md:28`).
   - That shows our config already sets more than 600 s, and nothing stops us. It does not show that the app honours more than 600 s on a blocking PreToolUse hook.
   - The row also leaves out ruling 58b, which set the 600 s kill "for now" (`guard-hooks-fail-closed.md:10`). Raising the kill reopens that ruling, not just "3 files".
4. **"The hung-read wait ... Debt `guard-hook-600s-recheck` measures it."** That debt is about whether the 600 s kill delays other things. Its probe measures how long a slow hook holds up the tool result and a queued message. It does not measure how long a GitHub read can hang. The plan conflates the two in "What I would build" and in its Unknown list.

**Simpler route:** none keeps the outcome with fewer acts. Raising the budget and keeping a reserve are the same subtraction from the kill. The arithmetic and the code are the same either way (`:2854`). The only open choice is the wording the owner approves: 65a replacing 61a, the earlier "the agent scan stops at the budget's end". The plan's own answer can say this in one line.

**Gaps:**
- The plan's "about 50 lines in 4 files" for dropping the reserve is a guess, and the code can answer it. The diff from main to PR 4180 touches 11 files. 14 of its lines name the reserve or `scan_ends`, not counting the tests. The real count is unknown, and the plan should count it rather than estimate.
- After the head read returns, `hooks/guard.py:3891-3905` still runs more rules (`refuse_ready_page`, `create_pr_link_hit`, `review_log_hit` and the rest). They run inside the 1.215 s tail. That tail (row `ready-hook-cleanup`) was timed on a Bash `gh pr view` call, not on an MCP update call.

**Input Needed:** none. These are fixes the planner or the orchestrator can make to the plan text, and none of them changes its acts.

**Next**
- **Fix the plan:** reword fail 1 to "unmeasured", add the condition to fail 2, add ruling 58b and the 3600 s evidence to fail 3, and re-point the debt cite in fail 4. Then replace the line-count guess with a real count.
- **Unknown:**
  - whether the app honours a timeout above 600 s on a blocking PreToolUse hook
  - how long a 4 MB agent-file read takes
  - how many agent files a session holds when it marks a PR ready
  - how long the rules after the head read take on an MCP update call
  - how long the head read takes on Mac and in the cloud
