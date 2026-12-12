# An owner ask has no tracked home that stays open

**What.** An owner ask is something the owner asks for in chat that is neither an answer to a question nor a grant. In every session in every repo, not only design work, such an ask has no tracked home that stays open. Three causes make asks drop silently.

1. **No home that stays open.** The feedback log (decision owner-feedback-inbox, which sends owner feedback to a log before the turn ends) takes `handoff` as the home of a `standing` item only. A `task` or `ruling` homed to `handoff` is refused. The handoff is rewritten whole at each checkpoint (glossary `handoff`), so a standing item there is not a durable home. After a compaction, the reorient message prints the open ruling, task and standing ids of that session's own inbox (`inbox_note`, `hooks/swlshiv_precompaction.py`). It prints ids only, and only for items that already have one. No brief for a designer or builder and no landing report reads the open items. A short plain ask needs no item (owner-feedback-inbox, Burst), so it gets no home. One that holds both a grant word (such as "approve") and an act or scope word (such as "merge" or "always") needs one item under the chat-grant check (`chat-grant-needs-home`, in the docstring of `hooks/feedback_guard.py`, about lines 103-111).
2. **App-led prompts are never saved.** A prompt that starts with an app `<system-reminder>` block is never saved, so the owner's words after it get no id at all. Debt `capture-drops-app-led-prompt` (the app-led prompt drop) and roadmap step `inbox-capture-app-block-drop` (its fix) hold it; neither is restated here. Such a prompt never reaches the inbox, so `inbox_note` has no id to list. Measured Dec 12 by a planning agent: 537 of 550 such owner messages since Dec 7 were missing, against 1 of 618 plain ones. The cause is inferred from that control. Whether the real payload carries the block is unmeasured (decision owner-feedback-inbox).
3. **A prose ask can be cut at a handoff rewrite.** The handoff prompt's keep list (`hooks/precompact_handoff_prompt.md`, step 4) keeps each open `[standing]` item's `fb-` id as a whole token, and the guard checks only ids. An ask held only as prose in the handoff has neither protection, so a rewrite can cut it, as the 2026-12-11 14:24 CST rows ask was.

Incidents: the owner's 2026-12-11 14:24 CST ask ("question options as rows rather than the columns we run now") and his 2026-12-11 14:35 CST ruling that Triage's latest reply stays expanded were both missed by the card mockup. Seen 2026-12-12.

Owed, not designed: every ask gets a tracked home the same turn and stays open until it ships or the owner drops it. `handoff` stops being a home for asks. Whoever briefs or lands work in that area reads the open asks.

**Where.** `hooks/feedback_guard.py`, the Stop check. Its `KIND_WORDS` maps `standing` to `handoff`. Its `HOME_KINDS` lets a `task` home name only the `todo`, `debts` or `notes` layout paths, or `step:<slug>` when some branch holds that step's file (`step_home`). Its `problems` checks that each open `standing` id appears in the handoff. `inbox_note` in `hooks/swlshiv_precompaction.py` prints the open ids after a compaction. The handoff keep list is `hooks/precompact_handoff_prompt.md`, step 4. `skills/project-ops/scripts/brief_from_step.py` (behind `bin/brief`) reads no feedback log, by grep (2026-12-12). `lint/report_guard.py` reads only the Stop hook's feedback record, by grep (2026-12-12). No code reads the log's open items for a brief or a landing report.

**Decision.** owner-feedback-inbox (owner feedback goes to a log before the turn ends).

**Retire.** Closed when `hooks/test_feedback_inbox.py` has cases that fail on main and pass after the fix. They show that a short lone ask, as well as a burst, gets a home outside `handoff` the same turn, and that the ask stays open at the next Stop until it ships or the owner drops it. The brief and landing-report part has no test file yet. The design names one. These cases do not close causes 2 and 3: cause 2 closes with debt `capture-drops-app-led-prompt`, and cause 3 has no test yet.

Seen: 2026-12-12 x1

## Ruling

Owner ruling, 2026-12-12 15:29 CST, the owner's words: "ther'es probably a larger concept point here than how narrowly you thought of this that ought to be applied, and i do agree that debt / guard ought tob e made/filed".

It covers filing this debt and a guard for the same gap. It does not cover the mechanism's design or the guard's build.
