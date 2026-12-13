# A check-in or seed with no source field may reach the plain model ask judge

**What.** A plain ask (model or override) in text a session or the harness wrote may reach the judge when no gate names that text. Measured, Claude Code 2.1.345: the prompt's own transcript record is not on disk when the hook runs, and the payload holds no `source`. So the transcript gates (`_system_prompt_last`, `_seed_record`) cannot see a check-in. `override.session_wrote` (decision `owner-override`, section The owner's words only) refuses the text a session scheduled (CronCreate, ScheduleWakeup), a `claude -p` run, and a child session's header. Still open: seed or event text in none of those forms, and a seed whose marks read as the owner's. A grant gives every role that model for its stated length, else until the next report or his next typed prompt.

**Where.** `hooks/override.py` `grant_model_ask`, `_system_prompt_last` and `_seed_record`.

**Decision.** `owner-override` (the owner override and its held model).

**Retire.** Close it when the installed Claude Code sends `source` on every UserPromptSubmit: check one typed prompt and one check-in with a hook dump. In a cloud session, also check that the owner's typed prompt does not carry `sdk`, which the schema names for the Agent SDK. If it does, the plain ask fails closed there, and `OPUS_ASK_SOURCES` must change. Or measure, from inside the hook, that a check-in's and a seed's records are in the transcript when it fires. Refusing an absent `source` is not a fix: it refuses every typed plain ask.
