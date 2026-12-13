# Judge moves from hooks to mods are open

**What.** Plan step E has four parts. Part (a) is partly done. The Edit and Write judges match `**/decisions/**` at any depth. Both prompts still say `when unsure answer {"ok": true}`, which repeats the refusal rule. Part (b) has a busy-state command hook, `hooks/sendmessage_state.py`. Notes ids `sendmessage-wording-judge-always` and `sendmessage-judge-blind-recvs` cite its open limits. Part (c) is not built: `hooks/swlshiv_precompaction.py` has no `$.model.complete` call. Part (d) is built (owner, 23:58 CST Dec 12, 2026, PR 4752): code reads each call before its model call. `spawn_judged` in `hooks/call_judge.py` lets only an Explore spawn on haiku or no model reach the model. `skips_wording` in `hooks/sendmessage_state.py` skips an agent-id recipient and an `Act:` message. `question_form.bare_pointer` and `chat_recommendation_miss` refuse before the question judge's call. The saving is measured only for the spawn and SendMessage judges, from 7.3 days of the log: 4,713 spawn calls with about 138 left (about 132 a week), and 50 SendMessage refusals with 4 real; the question judge's saving is unmeasured. The hooks that stay hooks are out of scope: `guard.py`, `rm_prompt_answer`, the janitor hooks, `stall_watch`, and the Stop watches.

**Where.** `settings.json` (the Edit and Write judge prompts, and the SendMessage hook entry). `hooks/swlshiv_precompaction.py` (part c). `hooks/sendmessage_state.py` (part b).

**Decision.** `haiku-prompt-hooks`, prompt hooks judge rules that no script can parse.

**Retire.** Each part is built on main, or ruled out in a decision record. The debt closes when no part is open. Part (a) closes when the `when unsure answer` sentence leaves both prompts.
