# The in service state turns a stale hook off

## The ruling

Owner, 2026-11-25 11:08 CST, question Q11 (second half; the first half is quoted in decision `owner-override`), on going 'in service':
"if these overrides could also allow me to grant turning off let's say a hook that's currently feeling stale and/or is being reworked (kinda like going 'in service' in a sense) that'd be lit"

Filed ruling: an owner-granted in service state turns a stale or reworked hook off. The Roles lane plans it.

Owner, 2026-12-03 21:57 CST, inbox entry fb-2157-2, question Q83:
"why can't it be scoped to either?"

Owner, 2026-12-05 18:06 CST, Mac mail e2be407ca476, on who the in service state reaches, to both options:
"but why couldnt it intuitively be either or / situational?"

Owner, 2026-12-05 18:27 CST, typed in the Mac lane's chat, Mac mail 28466eba7a04, on who the in service state reaches, option "Both (recommended). Gain: every session by default, or just this one when you say so. Lose: one more form to remember, build and test.":
"this"

Filed ruling: the in service state gets both reaches. It applies to every session by default. It applies to this session only when the owner asks for it. The 18:27 CST ruling is consistent with question Q83 and with pick 84b (inbox entry fb-2157-4).

What is ruled:

- The in service state is owner-granted. It turns a stale or reworked hook off.
- Reach: every session by default, as pick 84b (inbox entry fb-2157-4) already said. This session only when the owner asks.
- The in service state is an exception to the line "An override covers only the session where the owner typed it" in decision `owner-override`, by the 18:27 CST ruling's "every session by default".

What is not ruled yet. These are plan picks of the Roles lane, not owner words. They are open:

- The form of the grant words.
- The never-list: rules that never go in service. Whether the in service state can turn off a rule under "Outside every override" in decision `owner-override` is open.
- Hooks that block without `refuse()`. How the in service state reaches them is open.
- The recent-refusal gate: whether an in service grant needs a recent refusal, as `override <rule-id>` does in decision `owner-override`.
- Whether an owner-typed in service lift counts as a safety hole. The 2026-10-18 15:34 CDT ruling in decision `owner-override` says an act that a typed override lets through is not a safety hole. Whether that covers an in service lift is open.
- How long the state lasts: the plan leans to an end word only, with no timer; not ruled.

Not built. The build is a later PR. The follow-up `step:in-service-in-view` shows each in service state. It is a plan pick of the Roles lane, not an owner ruling. The owner asked, in pick 84b (inbox entry fb-2157-4), to always see the state; the note is how.

Kind: build
Plan: docs/decisions/in-service.md#the-ruling (all)
