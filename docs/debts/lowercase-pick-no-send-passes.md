# Lowercase pick with no send passes

**What.** A reply whose Input Needed offers a pick in lowercase shapes the pick check does not read passes with no send to the page writer: `a.` lines, `**a**)` lines, a lowercase `a:` list (not read as a pick either; the gap is named here, not closed), or one line `a) x; b) y`. `OPTION_LINE_RE` reads lowercase only as `a)` at a line start, and the inline readers read capital letters only. Likely in normal work: the chat form allows `a.` and `**a**)` option lines (`CHAT_OPTION_LINE`), so Claude may write them. The check had the same gap before the chat-form work.

**Where.** `hooks/pick_options.py`, `OPTION_LINE_RE` and `OPTION_INLINE_RE`; `lint/report_guard.py`, `offers_a_pick`.

**Decision.** `decisions-reach-a-clickable-pick`: a pick with options reaches a clickable control, and "What counts as a pick with options" names which shapes count.

**Retire.** Make `offers_a_pick` read each lowercase shape `CHAT_OPTION_LINE` reads (one home), and a one-line `a) x; b) y`. The check, not yet written: a case in `lint/test_report_guard.py` that sends nothing and offers `a. x` and `b. y`, then `**a**) x` and `**b**) y`, then `a) x; b) y`, and expects a Pick guard block (`lint/test_report_guard.py`). Until then main's behaviour holds.
