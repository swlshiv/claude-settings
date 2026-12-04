# Brief: the reply judge's limit goes from 20 s to 45 s (question 81, option 81b)

Branch: `reply-judge-limit-45` (new, from origin/main). One draft PR.

## The ruling

Owner, 21:54 CST Dec 3, 2026, typed in the Mac parent session's chat and relayed by Mac mail
a4cf442e0994: "approved", answering option "b: keep xhigh and raise the limit to 45 s. Gain: no
change in how it judges. Lose: a slow call can hold each reply up to 45 s."

Home: docs/decisions/reply-judge-samples-never-refuses.md (the reply judge's record). Rewrite its
limit sentence in place with his word, the option text and the time. If hooks/limits.json holds
the judge limits, the row there changes too, with its `source_kind`.

## The measure behind it

This PC, 21:42 to 21:46 CST Dec 3, CPU 97 to 100%, three real calls through
`decision_watch.invoke_model` (haiku, effort xhigh by default, prompt 9,280 characters): 14.9,
15.0 and 19.9 s wall, against the 20 s limit. On Dec 3 the reply judge timed out 16 times in 6
hours and passed those replies unjudged.

## The change

1. `MODEL_TIMEOUT` in hooks/reply_judge.py: 20 to 45 (or its row in hooks/limits.json, where the
   code reads it from there).
2. The reply judge's Stop hook entry in settings.json: its `timeout` from 25 to 50, so the hook
   outlives the model call.
3. The effort does not change (xhigh stays).
4. Add NOTHING else: no other judge's limit, no other hook row. Do not touch the guard matcher
   line in settings.json.

## Tests (test author first)

Prior test: the reply judge's own test file (find it: hooks/test_reply_judge.py or the case that
pins `MODEL_TIMEOUT`), the settings pin tests (lint/test_settings_*.py and any case that pins a
hook row's timeout), the fixed-number census (lint/find_time_pinned.py and hooks/limits.json
rows), and the Cost line pins. Re-point each case that expects 20 or 25 to 45 or 50, red on
origin/main; add a case that the hook entry's timeout is greater than the model limit, if none
pins that relation. Failure class: a case that expects exactly the old numbers is stale under
this ruling (re-point it, red then green).

## Done

Test author: cases red on origin/main, red run in the trailer. Builder: green; the record
rewritten; `python3 lint/check_cost_pins.py`, `python lint/find_time_pinned.py --check --base
origin/main .`, `check_ruling_kind` on the record, the hook catalog check
(`python3 lint/hook_catalog.py --check`) and the comment narration check pass, each run alone.
Never run `cheap-lints` in any form; run only the touched test files, through `verdict`.
Report in 8 lines or fewer.
