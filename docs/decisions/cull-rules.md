# How a cull runs

## The question

What rules govern a cull of rules, prose, guards, tests and records?

## Ruling

Owner ruling, 2026-10-17 11:56 CDT. The deletion fast path lives in decision `hold-unsafe-after-round-3`, and the notes tier in `roles-findings-are-debts-or-notes`. The rest:

- No history in the tree. A decision holds only a ruling in force, plus a one-line reason. One exception (owner, 2026-10-21): raw evidence lives inside the decision or debt that uses it, in an Evidence section of about 10 lines, deleted with that record. Delete a decision that a guard or check fully enforces with nothing left to say only when that guard's code or refusal text names both the mistake it stops and the harm (owner, 2026-11-29 12:34 CST, "approved", typed in Sim Manager's chat, on the option "(a) Tighten the clause that way (recommended). Gain: the October loss cannot repeat. Lose: fewer records leave the store; today, 2 stay."); otherwise it stays. Add no history section and no "previously" note.
- Prose leaves only with proof. The `lint/rule_mechanisms.json` row names a test, the test case name states the behaviour, and a mutant is killed. Keep a reminder of 3 words or fewer, plus the one-line reason.
- Exception to the 3-word cap (owner, waiting page item 238, pick a, 2026-11-06 12:17 CST): `git-never-discard-output` keeps "Keep git write output.", 4 words.
- Pages come first for every concept, then the cull, then splits per concept (owner, 2026-11-28 21:29 CST, "approved", for "Pages first for every concept, then the cull, then splits per concept"). No file moves or renames during the cull. The only additions are the prose-proof tests and text a brief names.
- A tracked file states a ruling once (owner, 2026-12-12 16:26 CST, confirmed 16:27), in plain words with its date, as `owner, 2026-12-12 16:26 CST: <plain statement>`, and does not quote him. One exception: a grant he gave keeps his exact words, because they set its limit. Session handoffs keep quotes. Reason: quoted spans cost tokens, and a second copy of a ruling goes stale.
- Round 1 of a review of a record that files a ruling compares the record with the ruling's meaning, read by its id and date. A record of a grant is compared with his exact words too (decision `docs-only-prs-skip-review`).
- Printed briefs keep main's form until the later brief step (owner, 2026-12-12 18:41 CST).
- Not yet done, a later slice: the quote lines of the concept pages and the generator that prints them (`_concept_store_lines` in `lint/hook_catalog.py`; built on branch `concept-lines-no-quotes`, held until the pages leave open pull requests), the lost-quote read in `lint/check_silent_undo.py` (it fires only when a whole record is deleted), the sweep of old records, the ruled store's `quote` field, and the readers of a grant (Grant lines, the no-blind-designer waiver, pauses in the feedback guard).

Owner answers, 2026-10-17 12:14 CDT:

- A kept decision is trimmed to its ruling plus a one-line reason. A one-line Kind is added where `lint/check_ruling_kind.py` needs it.
- A test-case rename is allowed for a prose-proof test. The change updates the mutants that name it in the same commit.

Owner answer, 2026-10-17 12:53 CDT: a lane may reword a line when the result has fewer lines and words than before and keeps the current reason. The owner gave no other reason.

## Why

The tree carries more records than a session can read. A cull keeps the rulings in force and drops the rest. The protected outcome: a session finds the current ruling fast, and no stale text misleads it.

Kind: process
Home: rule:speak-rewrite-superseded-in-place
