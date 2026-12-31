# The in service state turns a stale hook off

## The ruling

Owner, 2026-11-25 11:08 CST, question Q11 (second half; the first half is quoted in decision `owner-override`), on going 'in service':
"if these overrides could also allow me to grant turning off let's say a hook that's currently feeling stale and/or is being reworked (kinda like going 'in service' in a sense) that'd be lit"

Filed ruling: an owner-granted in service state turns a stale or reworked hook off. The Roles lane plans it.

Owner, 2026-12-03 21:57 CST, Mac mail b2154031fb33 (inbox entry fb-2157-2), question Q83:
"why can't it be scoped to either?"

The Sim Manager's reading of Q83 is that the state's scope may be one guard rule or a whole hook file. It is the Sim Manager's reading, not an owner ruling, so it sits under the plan picks below.

Owner, 2026-12-03 21:57 CST, Mac mail b2154031fb33 (inbox entry fb-2157-4), pick 84b. The Sim Manager relays it as "his end word only, every session", and his words end "... there so i always see it yanno?". The relay also says an in service guard is always in the owner's view.

Owner, 2026-12-05 18:06 CST, Mac mail e2be407ca476, on who the in service state reaches, to both options:
"but why couldnt it intuitively be either or / situational?"

Owner, 2026-12-05 18:27 CST, typed in the Mac lane's chat, Mac mail 28466eba7a04, on who the in service state reaches, option "Both (recommended). Gain: every session by default, or just this one when you say so. Lose: one more form to remember, build and test.":
"this"

Filed ruling: the in service state gets both reaches. It applies to every session by default. It applies to this session only when the owner asks for it. The 18:27 CST ruling stands on its own words. It is consistent with pick 84b (inbox entry fb-2157-4), which said every session.

What is ruled:

- The in service state is owner-granted. It turns a stale or reworked hook off.
- Reach: every session by default, as pick 84b (inbox entry fb-2157-4) already said. This session only when the owner asks.
- It ends on an end word only (pick 84b, inbox entry fb-2157-4, as relayed).
- It is always in the owner's view (pick 84b, inbox entry fb-2157-4, as relayed). The form of the note is a plan pick of the Roles lane, not an owner ruling.
- The in service state reaches every session by default, by the 18:27 CST ruling's "every session by default". A timed override reaches the session where the owner typed it, its agents, and a session that receives a relay of his words (decision `owner-override`, section "The owner's words only").

Plan picks of the Roles lane, not owner words. The owner has not confirmed them.

- Grant words. `in service <name>` grants every session. `in service here <name>` grants this session and its agents. `in service off <name>` ends that grant. `in service off` ends every grant.
- The words never start with `override`, so no override form reads them. Only an owner-typed prompt grants. The gates are the plain asks' gates.
- A name is one guard rule id or one hook file name.
- Veto. The names that never go in service are the ones in `SERVICE_NEVER`, in the override hook. That constant is the one list. The veto runs at grant time on the name, and again at lift time on the refusal's rule id. Its names include `load-brake` (the load brake), `guard-crash` (the refusal after a guard crash), `local_time.py` (the clock and prompt hook) and `rm_prompt_answer.py` (the hook that answers guarded delete prompts), and the pre-compact handoff family below. A hook name can be granted only when that hook lifts through `refuse()`. A grant for any other hook does nothing.
- Pre-compact handoff family. Plan pick of the Roles lane, not an owner word. The family never goes in service, by hook file or by rule id. The family is the handoff rules that `SERVICE_NEVER` lists: `compaction-audit` and the `handoff-` ids it holds (`handoff-unread` is the refusal for an unread handoff after compaction). It also holds the hook files `swlshiv_precompaction.py` (the hook that builds the handoff before compaction), its old-path shim `precompact_handoff.py` and `reread_check.py` (the hook that checks the handoff is re-read). A new `handoff-` rule joins the family only when it is added to that constant. A `guard.py` grant lifts none of them. The constant decides; this bullet only names the family.
  The constant also lists `agent-handoff-brief` (the guard rule for an agent's write of its parent's handoff). It is neither `compaction-audit` nor a `handoff-` id, and it is in the family too.
- A grant of a rule id is accepted only when a guard emits that id. A grant of a hook name is accepted only when settings.json wires that hook.
- No recent refusal is needed to grant. Unlike the one-act `override <rule-id>`, which needs one in the last 10 minutes (decision `owner-override`).
- Only refusals made through `refuse()` are covered. A hook that blocks without it gets no lift. The follow-up step `in-service-hooks-without-refuse` covers those hooks.
- An in service lift spends no override. It stays until the owner ends it.
- Safety. The 2026-10-18 15:34 CDT ruling in decision `owner-override` says an act that a typed override lets through is not a safety hole. The lane reads that ruling to cover an owner-typed in service lift.
- Scope: one guard rule or a whole hook file (question Q83, as the Sim Manager read it).

Build facts that differ from the picks, read from the code on main:

- The rule form accepts only ids that the rule audit's `emitted_rule_ids` lists. That list reads the guard files and the config watch hook. So `in service prose-judge` is refused ("no guard emits that rule id"), and `in service prose_judge.py` works.
- A hook grant lifts each refusal that hook makes, except one whose rule id is in `SERVICE_NEVER`. The lift notice then names both the rule and the hook: `in service: <rule>` and `in service: <hook>`.
- A grant for every session and a `here` grant for one name share one file. The last typed wins.
- Each grant and each end prints one context line. Each lift writes one guard.log line, `in-service`, and prints `in service: <name>` in additionalContext. A file that cannot be read is no grant: the refusal stands and the log gets `in-service-unread`.

The state has no band or line in view yet. That is the follow-up step `in-service-in-view`, held in the note of the same slug. Its form is a plan pick of the Roles lane, not an owner ruling.

The code and its tests are built and merged in the in service build PR. The visible note is not built.

Kind: build
Plan: docs/decisions/in-service.md#the-ruling (all)
