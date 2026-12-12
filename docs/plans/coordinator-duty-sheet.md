# Coordinator duty sheet: plan (approved 11:03 CST Dec 10, 2026, as a second PR)

Written 2026-12-11 19:37 CST. Lane: coordinator-duty-sheet. Read from origin/main: `docs/plans/coordinator-role.md`, `docs/decisions/session-tiers.md` (Coordinator, Delegation duties, Archive), the Coordinator bullet in `skills/project-ops/templates/operating-model.md`, and `skills/project-ops/templates/brief-coordinator.md`.

Input: the Coordinator session's eight gripes, numbered 1 to 8 in the order it sent them. Its counts are its own and unaudited.

Prior work: `bin/item-search --prior-work` at 19:33 CST Dec 11 searched 11 of 11 sources and found 0 hits. Related work: PR 4561 (the coordinator-role plan and the Coordinator bullet), PR 4630 (the Triage bullet), and draft PR 4658 (delegate-first wording for the Triage and Coordinator bullets and briefs). This plan edits none of those bullets or briefs.

## One home per duty

| Duty | Home (the one place it is written) | Others point to it |
|---|---|---|
| Handoff contents | The sheet's Memory and handoff section. The keep list stays in step 4 of `hooks/precompact_handoff_prompt.md` (decision `precompact-handoff`). | none; the sheet adds only the lane board's last read |
| Memory | Rule `building-memory-is-short-term` | the sheet points to it |
| Wake checklist | The sheet's Wake section | none |
| Start recipe | The sheet's Start section. The helper stays `bin/lane-start`. The start refusal stays a guard. | the brief's start line, after PR 4658 |
| Brief rules | The sheet's Brief section, which points to rule `roles-brief-contents` and rule `tokens-point-brief-at-files` | `brief-coordinator.md` (not edited here) |
| Archive | One section of decision `session-tiers` (Archive) | the sheet points to it and holds no copy |
| Reads to agents | The sheet's Wake section (the default list) | draft PR 4658 cross-references it |

## The sheet's sections

Five sections. Each names its home and adds only what no other home holds.

- **Memory and handoff.** The keep list is step 4 of `hooks/precompact_handoff_prompt.md`: the handoff path, the owner's open rulings with their homes, the Goal, and the working premises with their sources. The sheet adds the lane board's last read (ruling R54, the lane board). Memory is short-term. A fact with a tracked home on main leaves memory. The `fb-` ids (owner ruling ids) and `#N` tokens (PR and issue numbers) stay in the handoff until gripe 2 has a home.
- **Wake.** Read each standing session's use with `get_session`. Archive each finished session it started, per the Archive section. Send each lane that triage flags one line (ruling R56, point 3). An "Act:" note that asks for one send is done in the wake it arrives. The reply carries the result, with no ack first (gripe 7). Reads go to a read-only Explore agent by default: REST reads of PR state, lane board and roster sweeps, and any read that feeds a handoff or feedback log edit. The Coordinator makes its own edits (gripe 8). The ack-only sentence waits for gripe 1's fix.
- **Start.** Run `lease take coordinator` at start and after each resume. Start triage and the batch runner first, then the lanes. Take the start fields from `bin/lane-start`. Until gripe 6 has its helper, a Desktop session retypes them. Effort high. Model from decision `agent-model-cap`. Tags `cs-repo`, `cs-build:lane`, `cs-step` and `cs-topic`. A refused start goes to the owner as a card with `source_branch` and `branch_name` set. There is no fallback (decision `lanes-start-as-agents`). A lane does not start a lane. (gripe 4)
- **Brief.** Points to rule `roles-brief-contents`, which sets what a brief carries, and to rule `tokens-point-brief-at-files`. No gripe changes the brief rules. `brief-coordinator.md` is not edited here.
- **Archive.** Points to decision `session-tiers`, its Archive section. The batch runner archives a pull-request lane after its merge. The Coordinator archives each other finished session it started, at its next wake, after it reads the report (ruling R46). The sheet holds no copy.

## Gripe decisions

Each gripe gets one decision. FITS ROLE TEXT means the sentence goes in the sheet. Gripes 4, 7 and 8 do not go in the Coordinator bullet or the brief, because draft PR 4658 owns their text.

| # | Gripe, short | Decision | Where it lands | Why |
|---|---|---|---|---|
| 1 | Ack-only lane notes wake a turn, and the one-line relay guard then forces an owner line | NEEDS A HOOK OR GUARD | Note `ack-only-note-forces-owner-line` | The one-line relay guard (rule `output-tracking-turn-one-line`) forces the line. Role text cannot clear it, so the ack-only sentence waits for the guard fix. |
| 2 | Five `handoff-too-big` refusals; `fb-` ids and `#N` tokens must stay | NEEDS A HOOK OR GUARD | No new note. Repeat sighting of note `handoff-required-over-limit` (x1, 2026-11-23) | Same finding: the required parts alone can pass the 10000-token cap (decision `precompact-handoff`, item 1). A repeat sighting raises that note to x2, which is a debt by rule. Open question 4. |
| 3 | The compaction audit held sends and merges, about 19:01 to 19:09 CST | NEEDS A HOOK OR GUARD | Note `compaction-hold-refuses-sends` | The hold refuses every call but Read and Grep (decision `precompact-handoff`, item 16, "The hold"). Letting sends and merges pass changes the hold's reach. Open question 3. |
| 4 | `start_session` refused on untyped turns; no rule says who may start a lane | FITS ROLE TEXT | Sheet, Start section | The refusal stays. The sheet names the route: a lane does not start a lane, and a refused start goes to the owner as a card. Open question 2. |
| 5 | No duplicate-lane check on Desktop; the cloud check reads tags | NEEDS A HOOK OR GUARD | Note `desktop-lane-duplicate-check`, which cites debt `session-tags-not-readable` | Role text reaches only the Coordinator, and the duplicate came from another session. The lane board lists only lanes that need an act, so it cannot show a quiet live lane. |
| 6 | `lane-start` prints cloud fields that are retyped into a Desktop `start_session` call (about 1,500 words per lane) | NOT A ROLE MATTER | Code in `bin/lane-start`, a builder's step | A helper that prints a Desktop call is code. Work, in order, step 4. |
| 7 | Triage relays single "Act:" sends; the ack-and-relay hop costs a turn each way | FITS ROLE TEXT | Sheet, Wake section | The wake rule removes the ack hop. The hold that blocked the send is gripe 3. |
| 8 | The Coordinator did reads (REST PR states, feedback log edits, handoff edits) that an Explore agent could do | FITS ROLE TEXT | Sheet, Wake section (default read list) | Names the reads. Overlaps draft PR 4658, so this plan only cross-references it. |

## Work, in order

1. Write the sheet with the five sections above, including the sentences for gripes 4, 7 and 8. Check: each section cites its home, and `git diff origin/main --stat` lists only the sheet and the three notes.
2. File three notes, for gripes 1, 3 and 5. Check: `lint/check_record_slugs.py` passes.
3. The hook and guard fixes for gripes 1, 3 and 5 are separate steps. Triage writes each step, and only if the owner asks (only triage writes steps). Each starts with a red test on its defect (`test-practices` P2 and P12). Gripe 3 waits for open question 3.
4. Gripe 6, the Desktop start helper, is a builder's code step in `bin/lane-start`. It is named here, not built.
5. Gripe 2: open question 4 decides the note.
6. After PR 4658 merges, add pointer lines from its Coordinator bullet and brief to the sheet. Those files belong to PR 4658, so this waits for it.

## Lane-session finding (not a gripe)

- Lane tags `cs-step` and `cs-topic` exist in code (`hooks/shared_names.py`). A lane read the file. Nobody has checked the tags live.
- One probe: a self-archived lane sent no report to its parent (owner's page item 1154, owner pick c, 2026-12-11). One probe is n=1. Pick c's words are not quoted here. The Archive section cites them once they are read.
- No note yet. A second probe decides whether it is a debt (rule `roles-findings-are-debts-or-notes`).
- Related: debt `session-tags-not-readable` (gripe 5).

## Not in this plan

- Edits to the Triage and Coordinator bullets and to the briefs (draft PR 4658).
- Any hook, guard or `bin/` code (gripes 1, 2, 3, 5 and 6).
- The move of note `handoff-required-over-limit` to a debt file (open question 4).
- Step status. No step exists yet for this plan.

## Open questions

1. Where the sheet lives. (a) `skills/project-ops/templates/coordinator-duty-sheet.md`, beside `brief-coordinator.md`. (b) A `docs/` path. Recommendation: (a). The Coordinator's templates live there.
2. Whether a lane may start a lane (gripe 4). (a) No lane starts a lane. A refused start goes to the owner as a card. (b) A lane may start a named lane when the owner's page answer orders it. Recommendation: (a), which matches the Coordinator bullet now.
3. The compaction-audit hold (gripe 3). (a) Keep the hold as is. (b) Sends and merges pass, and lane starts stay held. (c) Only sends pass. Recommendation: (b), as the wish asks. The reach of the hold is the owner's ruling, not a fix.
4. Note `handoff-required-over-limit` (gripe 2). (a) Raise it to x2 and move it to a debt file, as its rule says. (b) Keep it at x1 until the next sighting. Recommendation: (a). Five refusals in one audit is a real incident (rule `roles-findings-are-debts-or-notes`).

Refuter: pending
