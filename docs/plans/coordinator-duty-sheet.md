# Coordinator duty sheet: plan (owner chat, 11:03 CST Dec 10, 2026; to be filed)

Written 2026-12-11 19:37 CST. Revised 2026-12-11 19:46 CST after the refuter's verdict. Lane: coordinator-duty-sheet. Read from origin/main: `docs/plans/coordinator-role.md`, `docs/decisions/session-tiers.md` (Coordinator, Delegation duties, Archive), the Coordinator bullet in `skills/project-ops/templates/operating-model.md`, and `skills/project-ops/templates/brief-coordinator.md`.

Approval: the owner approved this sheet as a second PR at 11:03 CST Dec 10, 2026, in owner chat. A search of origin/main and origin/roadmap found no record of it. It is to be filed.

Input: the Coordinator session's eight gripes, numbered 1 to 8 in the order it sent them. Its counts are its own and unaudited.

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
| Memory | Rule `building-memory-is-short-term` | None |
| Handoff contents | Step 4 of `hooks/precompact_handoff_prompt.md` (decision `precompact-handoff`) | Pointer only. Step 4 lacks the lane board's last read (ruling R54), which the coordinator-role plan names as handoff content. The gap is noted here, not fixed. |
| Brief rules | `brief-coordinator.md`, rule `roles-brief-contents`, rule `tokens-point-brief-at-files` | None |

## Gripe decisions

Each gripe gets one decision. FITS ROLE TEXT means the sentence goes in the Coordinator bullet, after draft PR 4658 merges.

| # | Gripe, short | Decision | Where it lands | Why |
|---|---|---|---|---|
| 1 | Ack-only lane notes wake a turn, and the Coordinator then sends an owner line | FITS ROLE TEXT | Coordinator bullet, after PR 4658: "End the turn with no reply on an ack-only note." | The relay guard only caps a relay-turn reply at one line, and an empty reply passes (`lint/report_guard.py`, `relay_reply_problem`, `len(lines) <= 1`). No guard forces the line, so the fix is the role's own reply. The earlier note for this gripe is withdrawn: its premise was wrong. |
| 2 | Five `handoff-too-big` refusals; `fb-` ids and `#N` tokens must stay | NEEDS A HOOK OR GUARD | New note `handoff-cap-ids-no-home` (x1) | The cap is a guard (decision `precompact-handoff`, item 1). The five refusals are the Coordinator's count and are unmeasured here. Note `handoff-required-over-limit` measured a different sample (2026-11-23), so this is not a repeat sighting, and no debt move follows. |
| 3 | The compaction audit held sends and merges, about 19:01 to 19:09 CST | NEEDS A HOOK OR GUARD | New note `compaction-hold-refuses-sends` | The hold refuses every call but Read and Grep (decision `precompact-handoff`, item 16, "The hold"). Open question 3. |
| 4 | `start_session` refused on untyped turns; who may start a lane | FITS ROLE TEXT, already on main | None new. Coordinator bullet line 10 (the one session that starts sessions) and line 23 (refused start goes to the owner as a card). | Answered on main. Open question 2 is withdrawn. |
| 5 | No duplicate-lane check on Desktop; the cloud check reads tags | NEEDS A HOOK OR GUARD | New note `desktop-lane-duplicate-check`, which cites debt `session-tags-not-readable` | Role text reaches only the Coordinator, and the duplicate came from another session. The lane board lists only lanes that need an act, so it cannot show a quiet live lane. |
| 6 | `lane-start` fields are retyped into a Desktop `start_session` call (about 1,500 words per lane) | NOT A ROLE MATTER | Code in `bin/lane-start`, a builder's step | A helper that prints a Desktop call is code. Work, in order, step 5. |
| 7 | Triage relays single "Act:" sends; the ack-and-relay hop costs a turn each way | FITS ROLE TEXT | Coordinator bullet, after PR 4658: "A note from triage that asks for one send is done in the wake that brings it; the reply carries the result, with no ack first." | The wake rule removes the hop. The hold that blocked the send is gripe 3. |
| 8 | The Coordinator did reads (REST PR states, feedback log edits, handoff edits) that an Explore agent could do | FITS ROLE TEXT, in draft PR 4658 | Cross-reference only | PR 4658 owns the Coordinator bullet's delegate-first wording. |

## Work, in order

1. After draft PR 4658 merges, add the two sentences for gripes 1 and 7 to the Coordinator bullet. Check: `git diff origin/main --stat` then lists only that bullet's file, and the two sentences sit in that bullet.
2. Gripe 2 note `handoff-cap-ids-no-home` and gripe 3 note `compaction-hold-refuses-sends` are filed in this round. Gripe 5 note `desktop-lane-duplicate-check` is filed too. Check: `lint/check_record_slugs.py` passes.
3. The follow-up steps for gripes 1, 3 and 5 are treated as asked under rule `parallelism-keep-going`. They serve the goal and can be undone. Triage queues them, since only triage writes steps. Each guard fix starts with a red test on its defect (`test-practices` P2 and P12). Gripe 3 waits for open question 3. Gripe 1's follow-up is the bullet sentence in step 1.
4. Gripe 6, the Desktop start helper, is a builder's code step in `bin/lane-start`. It is named here, not built.
5. Gripe 2's guard is not treated as asked. Its required parts are unmeasured here, so a measure comes first, then a step.
6. The lane-session finding below needs a second probe before any note.

## Lane-session finding (not a gripe)

- Lane tags `cs-step` and `cs-topic` exist in code (`hooks/shared_names.py`). A lane read the file. Nobody has checked the tags live.
- One probe: a self-archived lane sent no report to its parent (owner's page item 1154, owner pick c, 2026-12-11). One probe is n=1. Pick c's words are not quoted here. The Archive section cites them once they are read.
- No note yet. A second probe decides whether it is a debt (rule `roles-findings-are-debts-or-notes`).
- Related: debt `session-tags-not-readable` (gripe 5).

## Not in this plan

- Edits to the Coordinator bullet, the Triage bullet and the briefs before draft PR 4658 merges.
- Any hook, guard or `bin/` code (gripes 2, 3, 5 and 6).
- A debt move for `handoff-required-over-limit`. Gripe 2 is unmeasured here.
- The lane board's last read in step 4 of the prompt file (pointer only, above).
- Step status. No step exists yet for this plan.

## Open questions

1. Sheet or bullet sentences. (a) Bullet sentences (recommended): the Coordinator bullet is the one home, and the two new sentences are the only change. (b) A separate pointer checklist at `skills/project-ops/templates/coordinator-duty-sheet.md`, beside `brief-coordinator.md`, that points to the bullet for each duty. Recommendation: (a).
2. Withdrawn. Whether a lane may start a lane is already answered on main (Coordinator bullet line 10; decision `lanes-start-as-agents`, line 14). Rule `building-port-keeps-behaviour` says a question the record answers is not asked.
3. The compaction-audit hold (gripe 3). (a) Keep the hold as is. (b) Sends and merges pass, and lane starts stay held. (c) Only sends pass. Recommendation: (b), as the wish asks. The reach of the hold is the owner's ruling.

Refuter: refuter opus, 2026-12-11, HOLDS WITH CHANGES (gripe 1 premise failed, open question 2 already ruled, bullet is the one home, approval has no record, gripe 2 unmeasured)
