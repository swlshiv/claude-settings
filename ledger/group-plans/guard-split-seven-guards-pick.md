# Pick: guard-split lane's seven guard steps for its own misses (Dec 5, 17:58 CST)

Question: which of the guard-split lane's seven guard steps to build, which to defer, and how to group them. The owner ordered NO NEW LANES, so any build runs inside the guard-split lane after its slice 2 (or inside another existing lane). Each guard needs an incident (rule building-guard-needs-incident); a guard is deleted when its false alarms cost more than the harm it stops.

The lane's lean, word for word (PR sizes unmeasured until a builder reads merge/merge.py):
1. step:ready-runs-rule-audit (ready pass runs lint/rule_audit.py for a guard change): build, in one lane with 2 and 3.
2. step:retire-run-after-ready-merge (retired-names run after a ready pass merges main): build, same lane as 1.
3. step:ready-runs-never-raise (a failed read in the ready pass reads unknown, never raises): build, same lane as 1.
4. step:red-run-push-gap (a push right after a red run): defer until a second sighting; one sighting so far.
5. step:record-comment-free-text (a review-record comment takes no free text): build, one lane with 7.
6. step:pre-slot-silent-undo-after-merge (a silent undo check after a merge): defer until a second sighting.
7. step:review-record-verdict-wrapper (a review-record run through verdict hides the record body): build, one lane with 5.

Sim Manager's lean: take the lane's lean, with "one lane" read as one PR each for group (1, 2, 3) and group (5, 7), both built by the guard-split lane after slice 2, in that order. No new lane.

Context the refuter may check: the open sheet `ledger/claude-settings-open-work.md` holds each step line; merge/merge.py holds the ready pass; step:pre-slot-checks-on-final-head already holds 8 incidents of checks missed before or after the slot.

## Refuter verdict

(appended below)
Refuter (opus) 18:01 CST: REVISE. Steps 4 and 6 are already built (PR 4036; PR 4279, Silent undo in readyChecks): file new misses as incidents on those guards / step:pre-slot-checks-on-final-head, no own step. Steps 1 and 3 by two readyChecks lines in .github/stamp.json (`checks-2:Rule audit fixture suite`, `checks-hooks:Deny checks never raise suite`), a stopgap for final-head's "run every suite the diff reaches". Step 7 by removing `--review-record` from CHECK_FLAGS in hooks/guard_stream.py:251 (a false-alarm fix, not a new guard). Step 5 has no sheet line or incident: hold. Step 2 last: a ready-pass line saying the Retire-run cite needs a new run. Use the sheet text in briefs (pick misdescribed steps 2 and 3).

TAKEN 18:02 CST: the refuter's order, as the Sim Manager's pick, not an owner ruling: (a) stamp.json two lines + CHECK_FLAGS edit, small PRs in the guard-split lane after PR 4376; (b) step 6 miss as an incident on final-head; (c) step 2; (d) steps 4 and 5 only once their incident is named. Unknowns to measure first: test_checks_never_raise run time; whether a Windows ready pass runs a Linux-only suite (checks.yml:1311).
