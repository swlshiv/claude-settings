# Plan F1. compaction-audit: the owed refusal prints a remedy that leads straight into a second refusal (text fix, inside the owner's ruling)

**The refuter's changes win over the plan where they differ.**

## protects

Record: precompact-handoff, items 16 and 21. The rule stops a session from working on after a compaction with a handoff that lost rulings or open work. Incident: 2026-11-13 20:19 CST (runner 10), a session skipped the audit agent and nothing caught it, so the audit became enforced.
Owner rulings:
- 2026-11-12 21:11 CST: "maybe keep a standing thing in ur handoff to send a sonnet agent to cross check your transcript against ur handoff every compaction ? (same for coordinator)".
- 12:24 CST Nov 30, 2026: "agree" (the hold, with a safe exit if the agent dies).
- 11:20 CST Dec 13, 2026: "no fixed count or time limit may change a run".
- 2026-12-16 23:13 CST: keep the hold as is, option (a). The record (docs/plans/coordinator-duty-sheet.md, open question 3) paraphrases it; his exact words are not there.

## cause

Code read at origin/main 69a0eabe00.

PREMISES
- "After a compaction every call waits for the audit helper": holds in part. Read and Grep always pass (hooks/guard.py, the READ_ONLY_TOOLS return at the top of judge()). So do the printed brief command, a disk cleanup, a second `Audit:` spawn, TaskStop and check-ins. Every other main-session call is refused.
- "Two to three minutes": the record says more. Median 3.7 min and maximum 6.9 min over 54 audits (Dec 4 to 6, 2026).
- "10 refusals": unknown here. The log is on the Mac and guard-friction-lines.md does not exist.
- "The refusals are wrong": fails for the hold itself, which the owner ruled. It holds for one text defect, below.

CAUSE
The rule has two states with two texts.
1. Owed: AUDIT_REMEDY in hooks/reread_check.py:564-569 ends with "That spawn clears this check. Then repeat the call."
2. Held: that sentence stopped being true when the hold landed. The spawn now only marks the flag `sent` (audit_mark_sent, reread_check.py:395). audit_hold_judge (hooks/guard_handoff.py, refusal at line 1286) then refuses the repeated call with "end your turn now".
So a session that obeys the first refusal gets a second one. The Stop block uses the same constant through audit_reason (reread_check.py:577). How many of the 10 refusals this explains is unmeasured.

## change

1. In AUDIT_REMEDY (hooks/reread_check.py:569), replace "That spawn clears this check. Then repeat the call." with: "That spawn starts the audit and does not free the session. Do not repeat the call: end your turn. The agent's end wakes you. Rewrite the handoff from its report, then make the call." The guard refusal and the Stop block both change, because they share this constant.
2. In precompact-handoff item 16, add one sentence that states what the owed text says after the spawn.
No call that is refused today passes, so the ruling stands.

Order: a test-author writes the red case first, then a builder changes the text, then a record-writer edits the record.
Proof: the new case in section 43741, red on 69a0eabe00 and green on the fix, plus the family's suite.
Practices used: P1 (assert what the session is told in the guard's real output), P2 (red on a named old commit), P12 (add to the existing section, no new file).

## red cases

- Owed state, a Bash call: the refusal must not say to repeat the call, and must say to end the turn after the spawn. Red on 69a0eabe00.
- The Stop block for an owed audit carries the same new words. Red on 69a0eabe00.
- Two-step story: a Bash call is refused as owed, the `Audit:` spawn passes, the same Bash call is still refused as held, and both texts give the same instruction (end the turn).
- Green controls: the `Audit:` spawn, the printed brief command, Read, Grep and a disk cleanup still pass. After the report arrives, the Bash call passes.

## bypass

The change is text only, so it opens no new path. A reviewer will first try to read the new words as leave to work before the report. The two-step case closes that: the held state still refuses the call. The reviewer should also check that the printed brief command is byte-identical, because audit_helper_allows (reread_check.py:543) compares against it.

## files

- hooks/reread_check.py
- tests/guard/s43741-compaction-audit-hold.py
- hooks/test_handoff_wave2.py (its audit_reason case near line 2298, only if it pins the old ending)
- docs/decisions/precompact-handoff.md
- No overlap with the other session's guard_core.py, guard_frozen.py, guard_readonly.py or guard_paths.py

# Refuter: holds with changes

- Code read at origin/main 69a0eabe00. The premise holds. AUDIT_REMEDY (hooks/reread_check.py:564-569) ends with "That spawn clears this check. Then repeat the call." After the spawn, audit_mark_sent (reread_check.py:395) only writes `sent`. audit_hold_judge (hooks/guard_handoff.py) then refuses the repeated call. No ruling is touched, because no refused call starts to pass.
- The planned tests lose a proof. tests/guard/s43741-compaction-audit-hold.py:31 sets AH_HELD = "end your turn". Lines 164-165 use it as the mark of the HELD refusal. The new owed text also says "end your turn", so a guard that falls back from held to owed would still pass that check. Change: in the same PR, point AH_HELD at words that only the held text has, such as "is still running".
- The new words are false in two cases that the record names (precompact-handoff item 16, lines 57 and 66). A foreground `Audit:` spawn carries its report in its own result, so the next call opens and no agent end wakes the session. A payload with no transcript_path clears at the spawn. Change: say "If the agent runs in the background, end your turn; its end wakes you. If its report is already in the result, rewrite the handoff from it now." Add a foreground case.
- The Stop block uses the same constant (audit_reason, reread_check.py:575-577; printed at 1471 and 1477). A Stop has no call to make, so "then make the call" does not fit there. Leave those words out.
- hooks/test_handoff_wave2.py near line 2298 pins only the cite at the end of the text, not the old sentence. It needs no edit. The file list can drop it.
- Bypass: none found. The held state still refuses the call after the new text. The helper-command part of the text must stay byte-identical, as the plan says.
- How many of the 10 refusals this stops is unknown. The lines file now exists (/tmp/claude-0/s/536499221305/scratchpad/briefs/guard-friction-lines.md), but it has no compaction-audit section. The report must not claim that F1 fixes the 03:15 CST delay. It saves at most one refused turn per compaction.

## simpler route

Step 3 of hooks/precompact_handoff_prompt.md (lines 53-57) already says the right thing: end your turn after the spawn, its end wakes you, then rewrite. Replace the two false sentences with one short sentence that agrees with step 3. The extra sentence in record item 16 is optional: the record already describes the hold correctly.
