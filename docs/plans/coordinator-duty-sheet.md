# Coordinator duty sheet: plan (owner chat, 11:03 CST Dec 10, 2026, unbacked; to be filed)

Written 2026-12-11 19:37 CST. Revised 2026-12-20 12:42 CST. Lane: coordinator-duty-sheet. Read from origin/main: `docs/plans/coordinator-role.md`, `docs/decisions/session-tiers.md` (Coordinator, Delegation duties, Archive), the Coordinator bullet in `skills/project-ops/templates/operating-model.md`, and `skills/project-ops/templates/brief-coordinator.md`.

Approval, unbacked: the owner approved this sheet as a second PR at 11:03 CST Dec 10, 2026, in owner chat. A search of origin/main and origin/roadmap found no record of it. It is to be filed.

Input: the Coordinator session's eight gripes, numbered 1 to 8. Its counts are its own and unaudited. Two gaps from the owner, sent at 19:49 CST Dec 11 and relayed by the Coordinator, are numbered 9 and 10. An Explore audit at origin/main e0973199f0 read them. Its counts are the audit's, and some lines were read by head, not grep.

Prior work: `bin/item-search --prior-work` at 19:33 CST Dec 11 searched 11 of 11 sources and found 0 hits. Related work: PR 4561 (the coordinator-role plan and the Coordinator bullet), PR 4630 (the Triage bullet), and draft PR 4658 (delegate-first wording for the Triage and Coordinator bullets and briefs). This plan edits none of those bullets or briefs before 4658 merges.

## Default: no separate sheet

The Coordinator bullet in `operating-model.md` (lines 10 to 23) is the one home for role text. It already holds the start steps (`lease take`, `lane-start`, the trio of triage, batch runner and lanes), the archive pointer (ruling R46), the one-line send to a flagged lane (ruling R56), the reads that go to read-only agents, and the refused-start card. This plan adds no sheet by default. Open question 1 holds the alternative.

## One home per duty

| Duty | Home | Change in this plan |
|---|---|---|
| Start: who starts sessions, `lane-start`, `lease take`, the refused-start card | Coordinator bullet (line 10 says it is the one session that starts sessions; line 23 has the card). Decision `lanes-start-as-agents` (line 14) agrees. | None |
| Archive | Decision `session-tiers`, Archive section. The bullet points to it. | None |
| Wake: one-line send to a flagged lane (ruling R56) | Coordinator bullet | None |
| Wake: reads to read-only agents | Coordinator bullet ("Long reads go to read-only agents") | Gripe 8 is a cross-reference to draft PR 4658 only |
| Wake: a one-send note from triage is done in the wake that brings it (gripe 7) | Coordinator bullet | New sentence, after PR 4658 merges |
| Silent turn on an ack-only note (gripe 1) | Coordinator bullet | New sentence, after PR 4658 merges |
| Closing feedback ids at landing (gap 9) | Coordinator bullet holds the duty. The brief's Done-check holds only the check. | New sentence in each, after PR 4658 merges |
| Limit on what a lane sends its parent (gap 10) | `brief.md` line 50, the send rule for the lane's parent | Limit added to that line, after 4658 is confirmed not to touch that file |
| Memory | Rule `building-memory-is-short-term` | None |
| Handoff contents | Step 4 of `hooks/precompact_handoff_prompt.md` (decision `precompact-handoff`) | Pointer only. Step 4 lacks the lane board's last read (ruling R54), which the coordinator-role plan names as handoff content. The gap is noted here, not fixed. |
| Brief rules | `brief-coordinator.md`, rule `roles-brief-contents`, rule `tokens-point-brief-at-files` | None |

## Gripe and gap decisions

Each gripe or gap gets one decision. FITS ROLE TEXT means the sentence goes in the named file, after draft PR 4658 merges unless the row says otherwise.

| # | Gripe or gap, short | Decision | Where it lands | Why |
|---|---|---|---|---|
| 1 | Ack-only lane notes wake a turn, and the Coordinator then sends an owner line | FITS ROLE TEXT | Coordinator bullet, after PR 4658: "End the turn with no reply on an ack-only note." | The relay guard only caps a relay-turn reply at one line, and an empty reply passes (`lint/report_guard.py`, `relay_reply_problem`, `len(lines) <= 1`). No guard makes a turn owe a reply, so the role text sets the reply. The 19:00 to 19:55 CST measure (gap 10) found 0 ack-only notes, so the sentence is a rule for the case, not a measured fix. No note: no guard forces the line. |
| 2 | Five `handoff-too-big` refusals; `fb-` ids and `#N` tokens must stay | NEEDS A HOOK OR GUARD | New note `handoff-cap-ids-no-home` (x1) | The cap is a guard (decision `precompact-handoff`, item 1). The five refusals are the Coordinator's count and are unmeasured here. Note `handoff-required-over-limit` measured a different sample (2026-11-23), so this is not a repeat sighting, and no debt move follows. |
| 3 | The compaction audit held sends and merges, about 19:01 to 19:09 CST | NEEDS A HOOK OR GUARD | New note `compaction-hold-refuses-sends`. Follow-up step `compaction-hold-refuses-sends` (todo, no builder). | The hold refuses every call but Read and Grep (decision `precompact-handoff`, item 16, "The hold"). Open question 3. |
| 4 | `start_session` refused on untyped turns; who may start a lane | FITS ROLE TEXT, already on main | None new. Coordinator bullet line 10 (the one session that starts sessions) and line 23 (refused start goes to the owner as a card). | Answered on main. Open question 2 is withdrawn. |
| 5 | No duplicate-lane check on Desktop; the cloud check reads tags | NEEDS A HOOK OR GUARD | New note `desktop-duplicate-lane-check`, which cites debt `session-tags-not-readable`. Follow-up step `desktop-duplicate-lane-check` (todo, no builder). | Role text reaches only the Coordinator, and the duplicate came from another session. The lane board lists only lanes that need an act, so it cannot show a quiet live lane. |
| 6 | `lane-start` fields are retyped into a Desktop `start_session` call (about 1,500 words per lane) | NOT A ROLE MATTER | Code in `bin/lane-start`, a builder's step | A helper that prints a Desktop call is code. |
| 7 | Triage relays single "Act:" sends; the ack-and-relay hop costs a turn each way | FITS ROLE TEXT | Coordinator bullet, after PR 4658: "A note from triage that asks for one send is done in the wake that brings it; the reply carries the result, with no ack first." | The wake rule removes the hop. The hold that blocked the send is gripe 3. |
| 8 | The Coordinator did reads (REST PR states, feedback log edits, handoff edits) that an Explore agent could do | FITS ROLE TEXT, in draft PR 4658 | Cross-reference only | PR 4658 owns the Coordinator bullet's delegate-first wording. |
| 9 | Done feedback ids pile up. Nothing tells the Coordinator to close them at landing. The guard checks a closed line's home for some kinds only. | FITS ROLE TEXT, plus a do-now act. The grant-home change is dropped (draft PR 5094, closed). | Coordinator bullet, after PR 4658: "At each landing, add [closed] to that work's [task] and [standing] lines, and to its [ruling] line once the ruling's record is on main; a [note] needs a tracked home first." The brief's Done-check gets one check item: each landed work's [task] and [standing] lines carry [closed]. Do now: the Coordinator closes its landed work's ids by hand. No change needed to do it. | The open ids are the kinds in `OPEN_KINDS`: [ruling], [task] and [standing] (`hooks/feedback_guard.py`). The compaction note keeps open ids (`open_ids` call in `hooks/swlshiv_precompaction.py`). [question] is not an open kind, so closing [question] lines shrinks nothing. Closing a [task] or [ruling] line adds no new check: its home check runs closed or not (`_wanted_homes` in `hooks/feedback_guard.py`). Closing a [note] line needs a tracked home (`closed_problem`). No bullet, brief line or code writes the close step (the audit's read). Closing the ids also shortens the standing-id list the handoff keeps (gripe 2). The audit counts the Coordinator's feedback log at 62 open [standing] lines (the handoff keeps them), 71 [question] lines (answered) and 22 [note] lines (noted). The 71 [question] lines are not the pile. The "45 cannot close" count is mostly a misread: the home check holds only for [note] lines. The count of open [task] and [ruling] lines is not taken. A [page] line stays open: a closed [page] item is no grant home, and that bounced owner feedback row fb-2321-1 (`grant_problem`, its open-`[page]` condition). Row fb-2321-2 is unmeasured. Open question 5. |
| 10 | Notes reach only the Coordinator. Peer notes and turn notices skip repo hooks, and sends to standing sessions skip the judge. | FITS ROLE TEXT in `brief.md` line 50, for peer notes only. A sends guard for standing sessions NEEDS A GUARD and reverses the owner's loosening. | `brief.md` line 50, the send rule for the lane's parent: "send your parent only the hand-in, a question, a landing or a breakage" (step 2). | The act covers peer notes only. That is about half the measured volume (17 peer notes against 16 turn notices), and a brief sentence cannot reach turn notices. Line 50 already sends the lane's report and questions to its parent and hands its green head and branch to the Coordinator, so the limit names the hand-in too. A limit of "only to ask, report a landing, or report breakage" would bar that hand-in. No repo hook sees peer notes or turn notices. The app delivers them, and repo code reads only the frames (`lint/_transcript.py`, `peer_sender`; `hooks/shared_names.py`). No hook or mod filters notes by kind (the audit's read). Sends to a standing session skip the judge by the owner's loosening (`hooks/sendmessage_state.py`, lines 19 to 23). The Coordinator's transcript, 19:00 to 19:55 CST (the audit's measure): 17 peer notes (4 asks or blocked, 4 landings, 7 results, 1 Act, 1 crossed), 0 ack-only, and 16 turn notices. The volume is mostly status notes and turn notices, not acks. Whether an app setting routes notices to an agent is unmeasured. Open question 6. |

## Work, in order

1. After draft PR 4658 merges, add two sentences to the Coordinator bullet (gripe 1's silent-turn sentence and gripe 7's one-send sentence) and the gap 9 sentence. Add gap 9's check item to `brief-coordinator.md`'s Done-check. Check: `git diff origin/main --stat` lists only those two files, and each sentence sits where this step says.
2. After confirming that draft PR 4658 leaves `skills/project-ops/templates/brief.md` alone, add the limit to line 50 of that file: "send your parent only the hand-in, a question, a landing or a breakage". Check: the diff of `brief.md` changes line 50 only, and line 50 still hands the green head and branch to the Coordinator.
3. Notes for gripes 2, 3 and 5 are filed in this round: `handoff-cap-ids-no-home`, `compaction-hold-refuses-sends` and `desktop-duplicate-lane-check`. Check: `lint/check_record_slugs.py` passes.
4. The follow-up steps `compaction-hold-refuses-sends` (gripe 3) and `desktop-duplicate-lane-check` (gripe 5) are on the record branch, both todo, no builder. They are treated as asked under rule `parallelism-keep-going`. Each guard fix starts with a red test on its defect (`test-practices` P2 and P12). Open question 3 is ruled (keep the hold), so this plan names no gripe 3 fix. Triage decides the step's fate. Gripe 1's follow-up is step 1.
5. Gripe 6, the Desktop start helper, is a builder's code step in `bin/lane-start`. It is named here, not built. No step is filed for it by this plan.
6. Gripe 2's guard is not treated as asked. Its required parts are unmeasured here, so a measure comes first, then a step.
7. Gap 9's grant-home change was granted (open question 5), then dropped (draft PR 5094, closed). No lane builds it. Gap 10's sends guard waits for open question 6. Neither has a step or a note.
8. The lane-session finding below needs a second probe before any note.

## Lane-session finding (not a gripe)

- Lane tags `cs-step` and `cs-topic` exist in code (`hooks/shared_names.py`). A lane read the file. Nobody has checked the tags live.
- One probe: a self-archived lane sent no report to its parent (owner's page item 1154, owner pick c, 2026-12-11). One probe is n=1. Pick c's words are not quoted here. The Archive section cites them once they are read.
- No note yet. A second probe decides whether it is a debt (rule `roles-findings-are-debts-or-notes`).
- Related: debt `session-tags-not-readable` (gripe 5).

## Steps

- This plan's step is `coordinator-duty-sheet`. On the record branch, head bfb8b64ebf (read 20:03 CST), its status is doing. The commit that adds this revision carries `Step: coordinator-duty-sheet`.
- Follow-up steps, both todo, no builder, on the same record branch: `compaction-hold-refuses-sends` (gripe 3) and `desktop-duplicate-lane-check` (gripe 5). Their source line names the Coordinator's relay of 19:54 CST Dec 11.
- Gaps 9 and 10 have no step. Gap 9's change is dropped (open question 5). Gap 10's guard waits for open question 6.

## Not in this plan

- Edits to the Coordinator bullet, the Triage bullet and the briefs before draft PR 4658 merges.
- Any hook, guard or `bin/` code (gripes 2, 3, 5 and 6; gaps 9 and 10).
- A debt move for `handoff-required-over-limit`. Gripe 2 is unmeasured here.
- The lane board's last read in step 4 of the prompt file (pointer only, above).

## Open questions

1. Sheet or bullet sentences. (a) Bullet sentences (recommended): the Coordinator bullet is the one home, and its new sentences are the only role text change. (b) A separate pointer checklist at `skills/project-ops/templates/coordinator-duty-sheet.md`, beside `brief-coordinator.md`, that points to the bullet for each duty. Recommendation: (a).
2. Withdrawn. Whether a lane may start a lane is already answered on main (Coordinator bullet line 10; decision `lanes-start-as-agents`, line 14). Rule `building-port-keeps-behaviour` says a question the record answers is not asked.
3. The compaction-audit hold (gripe 3). Ruled: owner, 2026-12-16 23:13 CST: keep the hold as is, option (a).
4. Withdrawn. Gap 9's grant-home guard is open question 5, not a second question.
5. The closed-`[page]`-as-grant-home change (gap 9). Granted, option (a): owner, 2026-12-16 23:50-23:59 CST (exact minute not recorded): "approved". The change opened a safety hole and needed a net-value review. owner, 2026-12-19 14:58 CST: add a filing check to the change. owner, 2026-12-20 12:38 CST: ask a refuter; fine either way. A refuter's verdict took the pick: the change is dropped (draft PR 5094, closed). A closed `[page]` item is no grant home (decision `owner-feedback-inbox`). Why: with only the page filing check, a typed `[closed]` line with any existing page number passes any grant, standing ones included. An open `[page] -> page:<n>` item with its send already passes a filed grant (`grant_problem`, `page_problem`). `[page]` is not in `OPEN_KINDS`, so open `[page]` items add nothing to the open-id pile.
6. Whether to grant a sends guard for standing sessions (gap 10). (a) Grant it: a guard on sends to standing sessions. That reverses the owner's loosening (`hooks/sendmessage_state.py`, lines 19 to 23), so it needs the owner's grant. (b) No: role text first, starting with the line 50 limit in step 2. Recommendation: (b), no.

Refuter: refuter opus, 2026-12-11, HOLDS WITH CHANGES twice (first: gripe 1 premise, one home; second: gap 9 kinds, gap 10 clashes with brief.md:50)
