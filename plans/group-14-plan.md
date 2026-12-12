**Group 14 (spend and token-usage tracking): PLANNED.** One part of the queue entry is wrong. It says "No PRs", but PR 2662 (the per-batch spend log record) and PR 2663 (the usage brake record) both exist. Both closed unmerged on Nov 19. Their branches still exist and hold draft records. Three of the six steps are marked as in progress, but their lanes and PRs are dead.

**Premises**
- P1 [notes] Group 14 has no PRs. Source: queue file :81. **FAILS**: REST shows PRs 2662 and 2663 closed unmerged, and the branches `spend-log-batch-decision` (cb32cbba) and `usage-brake-decision` (3390b431) survive.
- P2 [ruling] Usage brake: 90% winds work down, 94% stops new work. Source: step `usage-brake`, owner Nov 11. **FAILS**: the owner replaced it. 21:03: the brake begins at the pause marker; it is not the hard stop. 21:43: the marker is 95% of weekly usage. Home: NO HOME YET (owner-decisions :284 and :287). No hook on main reads plan usage.
- P3 [read] `get_session` returns each session's cost. Source: restart-plan 3.15 and debt `lane-model-recheck` :3. **Holds for cloud only, and from a report, not measured. Fails on desktop**: `get_session self` returned no cost field (measured 21:48 CST).
- P4 [measured] No usage percent reaches a hook. Source: step `usage-hook-read-measure`. **Holds for cloud only.** New desktop evidence: `get_usage` returns weekly percent used (89% at 21:48 CST). This account has no 5-hour window. A hook cannot call that tool. Whether the statusLine input carries rate limits is unknown.
- P5 [notes] `token-spend-sources` is blocked because it needs the owner's computer. **Lifts**: the consultant runs on the Mac. Two of its parts are already done: cut a by PR 3010 (merged), and cut c, since `git-ci-wait-checks-in` already says "never past 55 minutes".
- P6 [read] The spend log has named readers: R33 and R34. **FAILS**: R33's step `model-table-one-home` is done (PR 3010). R34's PR 2904 closed unmerged. No live reader is left, so rule `outcomes-mechanize-rules` ("a log needs a named reader") applies.

**1. Items**
- **`usage-brake`**: still real. The load brake reads only memory and disk (`hooks/guard.py:5399-5401`, `:5633`), and no hook reads plan usage (git grep is empty).
  - Fix part 1 (record): new decision `usage-brake`, rewritten in place from the branch draft (`docs/decisions/usage-brake.md:1`, still says 90/94). It carries the 95% weekly marker, the 21:03 brake shape and the desktop `get_usage` measurement.
  - Fix part 2 (guard): extend the load brake at its existing start points, not a second brake. Add a reader of the newest `get_usage` result beside `own_session_read` (`hooks/own_session.py:97`).
  - Mistake it stops: Claude starts new lanes or agents past the marker. Harm: unsaved work is lost when the weekly limit hits.
  - Files: `hooks/guard.py`, `hooks/own_session.py`, a new `tests/guard/` case file.
  - Red tests: an Agent or start-session call at 95 is refused; at 94 it passes; an unread or stale reading is allowed, as the load brake does (`tests/guard/s39497-load-brake.py:997`); a push or handoff write at 95 passes (P11). Readings are synthetic, like `lb_reading` (P5, P8). Red first through `bin/red-run` (P2).
  - Class: defect to fix.
- **`usage-hook-read-measure`**: done. The desktop `get_usage` reading goes into the usage-brake record. Class: record to re-point.
- **`usage-brake-measure-record`**: blocked on PR 2663, which will never merge. Fold it into the record lane. Class: stale record.
- **`spend-log-per-batch`**: still real. The merge code has no cost read; its only rate-limit reads are GitHub's (`merge/merge.py:584-589`). Its premise fails on desktop (P3) and it has no reader (P6). Class: owner question (Q2).
- **`spend-line-format`**: depends on the spend log. It follows Q2. Class: owner question.
- **`token-spend-sources`**: real and unblocked. The work left is a read-only audit: spend by day, role, model and repo. Local data comes from each transcript's `cost-state` `modelUsage` entry (`docs/decisions/hook-inputs-carry-token-counts.md:39`). Cloud data comes from `get_session` `usage.cost_usd`. No test; it changes no code. Class: defect (unmeasured).
- **`haiku-spend-source`**: fold into the same audit. It reads the same transcripts. Whether `modelUsage` can tell the auto-mode permission check apart from the judge hooks is unknown; the audit says so either way.

**2. Lanes**
- **L1, record lane.** Starts now. Docs only. Files an owner ruling, so it gets one reviewer read (decision `docs-only-prs-skip-review`). Reuses the `usage-brake-decision` branch text.
- **L3, audit lane.** Starts now, in parallel with L1. Read-only Explore with the `Audit:` marker. Covers `token-spend-sources` and `haiku-spend-source`. Writes no file except its report.
- **L2, guard lane.** Starts after L1 merges and Q3 is answered. Test-author first, then the builder. It changes a guard's verdict, so a fresh reviewer reads it (`roles-each-layer-proves-once`; practices P2, P5, P8, P11).
- **Spend log.** Waits on Q2.
- **Step states.** Triage alone edits roadmap steps (`GLOSSARY.md:59`). It retitles `usage-brake` and closes or folds the other dead steps. Hand this to triage, not to a lane.

**3. Owner questions**
- **Q1. What is the hard stop, now that 94% is gone?** The 21:03 ruling says the 95% marker "is not the hard stop".
  - a) No separate stop; the account limit is the stop. **Recommended.**
  - b) A number you name.
  - L1 lands the marker in the meantime.
- **Q2. The spend log has no reader left. What replaces it?**
  - a) No per-batch log. Use an on-demand spend report from L3's method. **Recommended.** Departs from: restart-plan 3.15, which designs a per-batch log through `get_session`.
  - b) Name a reader, then build the log.
  - c) Drop it.
- **Q3. How does the guard get a fresh usage reading?** A hook cannot call `get_usage`.
  - a) Before a start call, the guard asks for one `get_usage` read in that turn. Cost: one tool call per turn that starts work. **Recommended.**
  - b) An unread reading is allowed. This is cheap, but the brake rarely fires.
  - Unanswered by the code. L2 waits on this.

**4. Close or drop**
- `usage-hook-read-measure`: already done.
- `usage-brake-measure-record`: folded into L1.
- `haiku-spend-source`: folded into L3.
- Cut c of `token-spend-sources`: already in place.
- `spend-line-format`: drop if Q2 is a or c.
- PRs 2662 and 2663: stay closed. Their branches feed L1. Archive them after it merges.

**5. Risks**
- Group 15's step `step-state-reads-live` also rewrites stale in-progress steps. Agree one writer so the two groups do not both edit the same steps.
- A brake that refuses on a stale or wrong reading cries wolf. Say "unread, allowed" in the record, and test the stale case.
- The owner moved accounts and plans a usage reset at 21:43. Readings are per account, so the first readings after the move may mislead.
- Cloud sessions stay unbraked, since no reading reaches a cloud hook. The record says so.
- The desktop status line mod has its own 95% warning (`mods/desktop-statusline/hooks/register.tsx:16`). It can drift from the decision's constant. File a note, not a lane.
- The load brake also uses 95 for memory (`hooks/guard.py:5399`). Name the new constant so the two cannot be confused.

Only read-only commands ran: git reads, REST reads, and two `get_usage` and `get_session` reads on this session. No files changed, and no background tasks are left to stop.

Next: start L1 and L3 now. L2 waits on Q3; the spend log waits on Q2.

Files:
- /Users/shivinate/Developer/claude-settings-consultant-queue.md
- /Users/shivinate/Developer/claude-settings-gripes-owner-decisions.md
- /Users/shivinate/Developer/claude-settings/hooks/guard.py
- /Users/shivinate/Developer/claude-settings/hooks/own_session.py