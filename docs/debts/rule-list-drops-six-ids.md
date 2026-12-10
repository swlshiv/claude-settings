# The guard's rule-id list drops six liftable ids

**What.** `rule_audit.emitted_rule_ids` is the one list of rule ids the guard can write to `guard.log`. Six ids that refuse through `refuse()` are not on it: `prose-judge`, `spawn-judge`, `question-judge`, `blind-brief`, `parallelism-no-mid-task-talk`, `past-ruling`. The list is not dynamic. It is a static read of source text, and two limits of that read drop these six (measured 2026-12-10 on main 9c30e51a56, the six ids absent from a 149-id list):

- It reads only `hooks/guard*.py` and `hooks/config_watch.py` (`guard_paths`, `emitted_rule_ids`). The six refuse from other modules: `hooks/prose_judge.py:32`, `hooks/call_judge.py:75`, `hooks/blind_brief.py:43`, `hooks/sendmessage_state.py:67,78`, `hooks/question_form.py:2459`.
- It takes only a string literal at the call (`guard_rule_names`: "A call that passes a variable names no id"). Each of the six is a module constant (`RULE = "prose-judge"`) that the call passes by name.

**Claude hits it** when a list reader meets one of the six: the timed `override <id> <n>h` in advance (decision `owner-override`, PR #4575) cannot take any of the six from the list, so each needs a refusal in the log's tail first; the in-service name check (`_service_refusal`), the never-fired report (`lint/guard_log_report.py`) and the rule-name check (`lint/check_prompt_rule_ids.py`) read the same list and also miss them. How often Claude meets one of the six is unmeasured.

**Where.** `lint/rule_audit.py`, `guard_rule_names` and `emitted_rule_ids`.

**Decision.** owner-override (a timed scoped grant accepts an id on the rule list), and in-service (a name the in-service veto allows is checked against the same list).

**Retire.** Every id a hook writes through `refuse()` is on the list, whichever module holds it and however the call spells it, and `lint/test_rule_audit.py` fails when a hook writes an id that is not listed.
