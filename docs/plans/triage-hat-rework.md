# Triage hat rework: plan (lane triage-hat-rework; owner, 14:45 CST Dec 11, 2026, relayed: "yeah tell it to spawn a lane tackling the triage session in the same manner"; typed 15:08 CST Dec 11 in the coordinator-role lane chat: "do so")

Step: triage-hat-rework (roadmap, filed by Triage, commit 8df918a58a)

Refuter: refuter opus, 2026-12-11, HOLDS WITH CHANGES (all three taken below: moves before the shrink, lane-question receive side, test covers the brief's lease sentence)

Pattern: plan `coordinator-role` (PR 4561, merge c40c0b811a). Prior work searched Dec 11: no open or closed PR, branch or main text does this; PRs 4408 and 4256 set the lease facts this plan reads.

## One home per duty

| Duty | Home | Others point to it |
|---|---|---|
| Role text a typed triage reads | `operating-model.md` Triage bullet (lint-checked, printed by `lease take triage`) | `brief-triage.md` keeps fill-ins, start step, done-check, report cap |
| Who may take the lease | decision `lease`, "The page writer holds the triage lease" | bullet and brief say: a lane takes `lease/triage` only when no Triage runs |
| Runner-state receive | Triage bullet keeps the receive act; the send side stays in the Batch runner bullet; decision `runner-state-on-record` holds the rest | no third copy |
| Lane question | lane sends it to its parent in the same turn; Triage files it on the page (skill `waiting-page`) | brief.md already says so |
| Lane list | the lane board row in the roadmap build (PR 4561) | bullet drops "keeps the list of the sessions the coordinator starts" |

## Work, in order

1. Test (red first): in `lint/test_check_project_ops_roles.py`, pin that the Triage bullet names the lease rule (a lane takes `lease/triage` only when no Triage runs) and that `brief-triage.md` carries the same lease sentence, holds no role text (no "Only triage writes" sentence, no Task section), and holds its Done-check and Report cap.
2. Rework the Triage bullet: the content pass. First move into it the duties only the brief holds (never mark the repo rolled out; the record branch never merges into main and Triage is its only writer; find parallel work for the coordinator to start; routine compaction and the role handoff note), and add the receive side of a lane question (a lane sends it to its parent in the same turn; Triage files it on the page). Drop stale text (the coordinator's list, "always writes the page" against the lease); one home for the runner-state receive; keep every live duty.
3. Shrink `brief-triage.md` to the Grant and header lines, start step, fill-ins, done-check, report cap. Fix its "Triage is the page writer: always" against the lease.
4. Check: `lint/check_project_ops_roles.py` and the touched test pass; `git grep` finds none of the removed sentences.

## Not in this plan

Writing the roadmap step (Triage files it). Hats code. The roster.

## Proof

The test goes red on the old text, then green. The diff touches rule wording, so a fresh reviewer reads it.
