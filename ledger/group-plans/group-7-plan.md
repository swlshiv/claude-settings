**Plan for group 7 (Stop-guard noise): 4 lanes, all able to run in parallel. Each lane starts with a measurement, because the cause of each false alarm is still unknown. Nothing built or edited.** Code read at origin/main 6ada05f809.

**Premises**
- P1 [notes] The group's files are hooks/feedback_guard.py and lint/report_guard.py (queue:48). **FAILS in part.** The check-in defect lives in the inbox capture hook, hooks/local_time.py:238-252. The stale-handoff stop check is in hooks/precompact_handoff.py:1011-1048.
- P2 [notes] PR 3691 (artifact read-backs) and PR 3701 (bash-input echoes) are ready (gripes:172). **FAILS.** REST: 3691 closed unmerged, 3701 merged.
- P3 [notes] PR 3824 (an agent's compaction sets no flag for its session) solved the no-compaction false alarm. **HOLDS.** REST merged; reread_check.py:278 `from_agent`; test_handoff_wave2.py:1865.
- P4 [notes] A partial Read still clears `handoff-unread` (gripes:256). **FAILS.** reread_check.py:292 counts line ranges; test_handoff_wave2.py:1951, :2515; PR 3840 merged.
- P5 [notes] The report guard skips report shape on a turn that landed nothing (notes.md:514). **HOLDS** (report_guard.py:3745). But see item 3.

**1. Items**

**Item 1. The inbox saves the session's own check-ins as owner messages: still real (yes).**
- Cause: `capture` never reads the payload's `source` field (local_time.py:238-252). Only a text prefix (:249) and bash echoes (:251) are skipped.
- override.py:127 `OPUS_ASK_SOURCES` already tells the owner's prompt from a CronCreate check-in (`schedule_wakeup`, test_local_time.py:1710-1712).
- Fix: move that tuple to hooks/shared_names.py (one home). `capture` then skips only the named non-owner values (loop_wakeup, schedule_wakeup, poll_event, system). An absent or unknown `source` is still saved, per debt `opus-ask-scheduled-text` (check-ins that may reach the Opus judge), line 9.
- Files: hooks/local_time.py, hooks/shared_names.py, hooks/override.py.
- Red test (hooks/test_local_time.py): a grant-word prompt with `source: schedule_wakeup` writes no inbox line. Controls: `user` and an absent source are both saved. Test practices P2 (red first on a named old commit), P11 (test the cases the rule allows).
- Class: defect.
- First act: one hook dump of a real CronCreate fire. Does it carry `source`? Unmeasured (debt `opus-ask-scheduled-text`:3).

**Item 1, folded: the guard demands a send the owner paused: still real (yes).**
- No item form exists for a paused send. The block names no session (feedback_guard.py:1719-1722).
- Text half, built now: the reason names the expected tags `cs-build:triage` + `cs-repo:<repo>` (decision `owner-feedback-inbox`:56). The 10:42 CST ruling allows a reword that keeps the meaning.
- Verdict half: owner question Q1.

**Item 1, folded: non-messages need items: partly real.**
- Solved: bash-input (PR 3701, local_time.py:251).
- Open: `<teammate-message`, `<webhook-payload`, `<wake` (debt `inbox-saves-other-notices`:3; shared_names.py:47-48 keeps them out of `MACHINE_TAGS` by ruling).
- Open: a burst of short go-aheads (`owner-feedback-inbox`:39-41).
- Both go to the owner (Q2, Q3).

**Item 2. The stale-handoff stop check fires right after compaction: still real (yes).**
- `_checkpoint_facts` compares context-size buckets only (precompact_handoff.py:1035-1048). `run_nudge` reads no handoff age (:1414-1450). The record says so: "A rewrite does not reset it" (precompact-handoff.md:83).
- Why messages pass a checkpoint right after a compaction is unmeasured.
- First act: read the consultant's transcript and nudge.json at 22:21, 02:18 and 08:39 CST.
- Fix: also require at least `NUDGE_STEP // 2` tokens since the later of the handoff's last write and the last compact_boundary.
- Files: hooks/precompact_handoff.py; rewrite precompact-handoff.md:83 in place.
- Red test (hooks/test_precompact_handoff.py, beside `case_nudge` :457): a compact_boundary, a handoff minutes old, and a bucket rise. Expect no block today's code gives. Control: the same transcript with an old handoff still blocks. Fixture sizes come from the consultant's real transcript (test practice P8, fixtures from real data).
- Class: defect.

**Item 3. The report-shape guard fires on a turn that landed nothing: unknown. Two candidate defects on main.**
- (a) Every refusal on an unlanded turn gets the suffix " (rule reports-order-of-labels)" (report_guard.py:3764). So a hand-off, relay or pick refusal reads as the report-shape guard.
- (b) The turn anchor `is_last_human` (report_guard.py:3693-3696; lint/_transcript.py:42-64) skips a queued owner message (`queued_command`, typed while the session runs; _transcript.py:77-82). An unlanded reply to it then inherits the earlier turn's landing.
- First act: read the banchi refusal from 2026-11-23 10:05 (its own transcript, not the export).
- Fix (a): each reason cites its own rule. lint/rule_mechanisms.json and 3 test files pin the suffix.
- Fix (b): anchor on `owner_text`.
- Red test (lint/test_report_guard.py): an unlanded turn with a hand-off refusal must not cite reports-order-of-labels; or a `queued_command` after a landed turn passes.
- Class: defect. If neither cause reproduces, close as unreproduced.

**2. Lanes (all four touch different files, so all can run in parallel)**
- Lane A, `inbox-skips-checkins`: item 1. Stops after its measurement if `source` is absent.
- Lane B, `repo-send-names-triage`: the text half now; the paused-send form after Q1.
- Lane C, `nudge-keys-on-handoff-age`: item 2.
- Lane D, `report-reason-own-rule`: item 3.
- Each lane needs a test-author first and a fresh reviewer, because each one moves a check's verdict or its refusal text.
- Each loosening PR carries the guard.log count of refusals against real catches (owner ruling 10:42 CST).
- Merge: M3 (clean merge with the base tip, own run green) and M7 (notes as their own files). Rounds per `hold-unsafe-after-round-3`.

**3. Owner questions (each lane keeps working meanwhile)**
- **Q1. A paused repo send.**
  - (a) A `[repo]` item may carry `paused: <ruling and time>`. The guard skips the send and lists the item in its message.
  - (b) Keep today's workaround: re-kind it as a note.
  - Recommend (a). Lane B builds the text half meanwhile.
- **Q2. A burst of short go-aheads.**
  - (a) Keep the burst rule.
  - (b) One item may cover a run of messages.
  - Recommend (b).
- **Q3. Skip `NOTICE_FRAMES` in `capture` too?**
  - (a) Yes, once Lane A shows `source` covers them.
  - (b) Keep ruling one tag at a time.
  - Recommend (a). It would close debt `inbox-saves-other-notices` by its own Retire line.

**4. Drop or close**
- The no-compaction false alarm: closed by PR 3824.
- The partial-read clear: closed by PR 3840 (reread_check.py:292).
- PR 3691: closed unmerged. Artifact read-backs merged under PR 3752 (facts:216).
- The note `report-on-empty-turn-unchecked` (notes.md:514) is past its Until date (2026-11-19). It is the opposite gap (nothing refuses a report on an unlanded turn), so it is for the cull, not this group.

**5. Risks**
- CronCreate fires may carry no `source`. Lane A then cannot fix this by the payload, and needs a debt or an owner call.
- A cloud prompt the owner typed may carry `sdk` (debt `opus-ask-scheduled-text`:9). The skip list must leave it out, or owner feedback is lost.
- Lane C could hide a nudge after one big turn that follows a fresh handoff. The `NUDGE_STEP // 2` bound limits that.
- Lane D's suffix change shifts how lint/rule_mechanisms.json and lint/test_rule_audit.py count refusals per rule. Re-point both, red then green.