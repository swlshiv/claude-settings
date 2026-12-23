# Some reply-check log lines hold too little to judge

**What.** A reply-check refusal's line in guard.log holds what the check stopped, cut at 120 characters. Where a check's refusal opens with long fixed wording and lists no line of its own, the cut leaves little of the stopped text: `report-shape` keeps the start of an item at most, `model-name` cuts off after the item's title, and `hand-off` and `unstarted` never hold the offending line. Mistake: Claude claims a false alarm it cannot judge from the log. Harm: the guard cull reads the transcript for those checks.

**Where.** `lint/report_guard.py` `stopped_text`; `hooks/guard_core.py` `LOG_MAX_MATCHED`.

**Decision.** `guard-remedy-not-to-owner` (each Stop refusal is logged).

**Retire.** A case in `lint/test_report_guard_log.py`: a `report-shape` refusal's line holds the offending item's text.
