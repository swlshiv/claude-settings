# A factual correction of a record line that is false against main needs no grant

## The ruling

Owner, 13:47 CST Dec 6, 2026. He typed it in the Lucidity lane's chat, and the Coordinator relayed it. The lane had asked for a grant to rewrite two stale "not built" Status lines. The owner's words, as the ruled store holds them under ruling `own-fact-fix-needs-no-grant`:

- "u shudnt have needed to ask?"
- "the fact u had to ask is a gripe for coordinator"

The reading below is the Coordinator's. It is filed as relayed. The owner has not confirmed it in more words.

- A factual correction of a record line that is false against main needs no grant. The correction cites the commit that proves it.
- The stale-decision protocol (CLAUDE.md rule `outcomes-stale-decision-protocol`) covers a rotted argument. It does not cover a false status line.

This does not cover:

- A change to a ruling, a rule, a grant, or the ruling text of a decision. Each still needs the stale-decision protocol and the owner's grant.

The CLAUDE.md sentence that states this reading is step `fact-fix-not-a-grant`. This record does not add that sentence.

## Incidents

- 13:13 CST Dec 6, 2026: an over-ask. The Coordinator's handoff premise P8 (one premise in its handoff) asked for a grant that this reading does not need. Folded into step `handoff-ruling-guard`.
- 13:47 CST Dec 6, 2026: an over-ask. The Lucidity lane asked for a grant to rewrite two stale "not built" Status lines, in decisions `open-work-to-roadmap` and `gripe-loop`. Port commit fb809fe8db exists on origin/roadmap. The ruling above is the owner's answer to this ask.

## How it is caught

- The question-form hook (`hooks/question_form.py`) calls `past_rulings`, which reads decision records. A question that shares words with this record gets it as a candidate for the judge.
- Slice S5 (`grant-asks-read-claude-md`) of the shared-savings decision (`shared-savings-every-surface`) will widen that read to CLAUDE.md rule sentences and Standing grants bullets. Its ruling 5 orders this. The owner picked "Record plus wider read" in the question box on Dec 6, 2026. Until S5 lands, the read does not cover CLAUDE.md.
- No new refusal rule. The read only adds candidates for the judge. No guard refuses a grant ask because of this record.

## Measured rank

RANK-PLACEHOLDER

## The cost

Markdown only. No process starts, and no file is written at runtime.

Kind: process
Home: rule:outcomes-stale-decision-protocol
