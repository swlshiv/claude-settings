# Question 63 plan, refuter verdict (returned 23:11 CST, word for word)

**Verdict: revise.** The pick holds: one head read, taken after the agent scan, built on top of 60a+. Three things change the build: it adds parts the outcome does not need, it leaves out the record edits, and it brings back a reserved time share without saying so.

No extra parts were found in the input. The file holds the brief and the plan only.

**Premises** (main 2c7e156a53, PR 4180 head 57dcaa4456)
- **P1 holds.** On main, the scan runs at guard_merge.py:2834. The second head read is at :2852. When that read fails or the budget is gone, it lets the mark through: `continue` at :2845-2854.
- **P2 holds.** At the PR head, `ready_page_read` stores the head at :567-568. The scan runs later, at :2838. The mark rule only looks up what was stored, at :2847-2850.
- **P3 holds.** The push guard checks only pull requests that are not drafts (:668). The confirm needs the live head's own run green (merge.py:6597-6627).
- **P4: unknown.** The plan says so honestly.
- **P5 holds.** The plan says the 63 ruling has no home yet. Its build still names no act to give it one (see Gaps).
- **P6 is ambiguous, and the plan flags it correctly.** page-read-cap-plan.md:50 does read the head before the pass shas. That plan is approved but not built, so 63b differs from a design, not from code.
- **P7 holds.**
- **CI cycle (median 37.6 min, n=209): unknown.** My brief names no gh call, so I could not check it. Decision ready-mcp-mark-guard:20 gives 44 min for one run (n=1), which is about the same size.
- **"Once 60a+ lands, one read after the scan is the natural order": holds.** Under route C the page verdict is "a pass names the head". That needs the full set of pass shas first, so the head read comes after the scan anyway.

**Simpler route**
- Under route C, the page rule never refuses anything of its own when the transcript can be read. A pass on the head means "current". No pass means "skip", and then the mark rule refuses. The only refusal left is an unreadable head, and the mark rule can give that.
- The simpler build: when the transcript is readable, the page rule skips. The mark rule keeps main's own read after the scan (:2843-2854), and a failed read refuses instead of passing.
- That is still one head read per mark and still no window. It needs no `_READY_PAGE_HEADS`, no pass-sha cache shared between the two rules, and no `Host.head`.
- What it gives up:
  - 34d's literal wording, "the mark rule uses the page rule's read". The owner's words "a shared space / read" are still met by having one read.
  - The behind-tool remedy text in `READY_PAGE_BEHIND_REASON` when the head read fails. The mark rule's reason would show instead.
- If the plan keeps its own shape, it should still drop `Host.head`. In the transcript case it reads the head directly with `host.pr`. In the no-transcript case the mark rule passes at :2829 and never uses the handed-over head. So "merge.py keeps `Host.head`" edits the merge tool for nothing.

**Gaps**
- **No record work is planned.**
  - Decision ready-mcp-mark-guard needs lines :13, :15 and :28 rewritten. At the PR head they say the mark rule makes no read of its own and the scan runs to the end of the 50 s budget.
  - The comment block at guard_merge.py:469-486 needs the same rewrite.
  - The 63b ruling needs a home before merge (rule output-answer-has-a-home).
  - The gap from hook exit to the mark landing needs a debt or a note (rule roles-findings-are-debts-or-notes).
- **A reserved time share comes back.** The head read now follows a scan that, under 61a, runs to the end of the budget. So the scan has to stop early, which brings back the reserve PR 4180 deleted (`READY_MARK_READ_TIMEOUT`, 20 s on main). The plan names the change to 61a, but it pushes the size of that reserve onto 59a's "measured tail". It needs an act that measures one head read's time, or the reserve becomes a number we chose (rule outsider-fixed-numbers). The owner approved 61a as "the scan stops at the budget's end", so this change goes back to him.
- **The bundle is large.** It joins 34d, 63b, 60a, route C, 59a and 58b in one lane that changes a guard's verdict. The plan's reason holds: PR 4180 alone is 63a, and 63a is ruled out. But it leaves main with the fail-open second read until the whole bundle lands. Small interim: two `continue`→refuse edits on main (:2845, :2853-2854), separate from 63c.
- **The false-alarm case for the third route uses the wrong number.** "Up to 848 agents" counts agent files per session, not agents running at mark time, which is what `scan_jobs` checks (guard_stream.py:1664). How many run at once is unmeasured. Rejecting the third route still holds on the other grounds: nothing ties an agent to a branch, and it misses the runner's merges, other sessions and pushes from Bash.
- **The time cost is stated, and it is not small.** When X' is a good commit, 63a costs no extra CI, because the confirm's heal commits carry X''s proof (merge.py proven_head). 63b costs one more ready pass, about 20 min under load (n=1). 63b pays that back only when X' is broken, which saves about 40 min of red CI. How often X' is broken is unmeasured. Between 63b and 63c, 63b still costs less, so the pick stands.

**Strongest argument against 63b, and the answer:** the plan names it and answers it well enough. A read taken after the scan fails late on a heavy session. A read taken before the scan has the same failure, or it lets X' through.

Files:
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard.py
- C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\ready-mcp-mark-guard.md
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\page-read-cap-plan.md
