# Role overhaul: plan (draft, not granted)

Owner ask (2026-12-22 14:59 CST, typed): "let's get the proper full overhaul workflow where they're all aligned, well made, effective, etc".

Read at `origin/main` 0934d9fc23a. A planner wrote it. A refuter said "revise", and this text takes each of its changes.

Refuter: refuter opus, 2026-12-22, REVISE (each change taken: path lines stay, a reminder line at compaction and resume, no new lane or arbiter delivery code)

## What a good role has

1. One home for its duties: its bullet in `skills/project-ops/templates/operating-model.md`.
2. The bullet names what the role owns, never does, and hands to agents, by kind of call.
3. A start step, and a done-check that a command or a record can answer.
4. No line that goes against a ruling, or states a duty that nothing built can do.
5. Its holder sees the current text after a start, a resume or a compaction.
6. Its brief holds only the grant, the fill-ins, the start step, the done-check and the report cap. A brief repeats role text only where copying is the only way (decision `session-tiers`, "Role text in a brief").

## Delivery

- `lease take <hat>` keeps its two path lines and also prints the role's bullet. New sessions then see the text with no second copy.
- After a resume or a compaction, a holder gets one line: "you hold `<hat>`; run `lease take <hat>` now". The homes are `hooks/session_start.sh` and `hooks/swlshiv_precompaction.py --reorient`.
- If holders do not obey that line, the hook prints the text itself. That is a second step, and its output cap needs a check first.
- The arbiter and the lane get no new delivery code. A duty a lane misses goes into `brief.md`.

## Why the text is not enough today

- A take prints paths, not text (`_role_lines`, `hooks/lease.py`).
- No line orders a local holder to take again after a compaction. The briefs say "after each resume".
- The Coordinator's last take was Dec 7. It had 18 compactions and 6 resumes after it (the planner's count, not re-checked).
- Not shown: that old text is why delegation is weak.

## Lanes

A and B run together. C follows A. D runs at any time.

| Lane | Does | Proof |
|---|---|---|
| A, delivery | Take prints the bullet; a holder is told to take again | A red case for each: the bullet prints; a compacted holder sees the line; a session that holds no hat does not |
| B, measure | An on-demand script that counts, in one transcript, the calls a role should hand to agents | A fixture transcript gives known counts |
| C, text | Bullets and briefs meet the standard. Duties below the bullets move into a bullet, or the take names their section | No hat brief has a `## Task` section |
| D, agent files | Each file in `agents/` meets items 2 to 4 | Each line read against the standard and decision `agent-model-cap` |

Lane notes:

- A: `test_a_take_of_another_hat_prints_no_delegate_first_line` fails on any added line that holds "delegat", and the Consultant bullet holds one. Re-point the case. Decide whether `DELEGATE_FIRST` stays once the bullet prints.
- C: the tests that require a brief to repeat its bullet are re-pointed (`lint/test_check_project_ops_roles.py`, the Triage and Coordinator classes). Ruling `own-brief-size-brevity-no-repetition-old-size-rough-reference` covers it.
- C: settle one clash in the operating model: runner state goes by `send_message` in one place and by the git mailbox in another.

## Did it work

Count handed-off kinds of call as a share of all calls, per holder, with lane B's script. The share of agent calls follows the work mix, so it is not the measure.

Rough baseline (the planner's pattern counts, not re-checked):

| Holder | All calls | Commit or push | GitHub | Page data | File reads | Agent calls |
|---|---|---|---|---|---|---|
| Triage, from Dec 21 | 1,008 | 229 | 32 | 67 | 33 | 8 |
| Coordinator, Dec 7-17 | 2,095 | 27 | 192 | 7 | 99 | 49 |

After one week of use, check that each start, resume and compaction showed the current text, and that the share fell.

## Open choices for the owner

1. Delegation beyond text: measure for a week first (recommended), or also add a guard now on Triage's page-data reads.
2. Arbiter: keep it with no hat (recommended), or fold it into the consultant.

## Steps and pull requests it touches

- Fold into these lanes: `consultant-role-placement` (C), `spawner-fan-out-check` (B), `role-md-no-override-opus` (D).
- Close with lane A if its wording is gone: `session-start-role-line`.
- Keep apart: `consultant-tag-retired-readers`, `batch-runner-scales`.
- Pull requests 2851, 3222, 3286, 3699 and 3702 touch role text. None closes here; each merges main after lane C.
