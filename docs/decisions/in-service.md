# The in service state turns a stale hook off

## The ruling

Owner, 2026-11-25 11:08 CST, question Q11 (second half; the first half is quoted in decision `owner-override`), on going 'in service':
"if these overrides could also allow me to grant turning off let's say a hook that's currently feeling stale and/or is being reworked (kinda like going 'in service' in a sense) that'd be lit"

Filed ruling: an owner-granted in service state turns a stale or reworked hook off. The Roles lane plans it.

Owner, 2026-12-03 21:57 CST, Mac mail b2154031fb33 (inbox entry fb-2157-2), question Q83:
"why can't it be scoped to either?"

The Sim Manager's reading: it allows both forms, one guard rule or a whole hook file, chosen by the name the owner types. Filed ruling from it: the in service state's scope may be one rule or a whole hook file. Q83 is about what the grant covers, not which sessions it reaches.

Owner, 2026-12-03 21:57 CST, Mac mail b2154031fb33 (inbox entry fb-2157-4), pick 84b. The Sim Manager relays it as "his end word only, every session", and his words end "... there so i always see it yanno?". The relay also says an in service guard is always in his view: a mod band or line, plus the waiting page and roadmap branch of each repo that keeps one.

Owner, 2026-12-05 18:06 CST, Mac mail e2be407ca476, on who the in service state reaches, to both options:
"but why couldnt it intuitively be either or / situational?"

Owner, 2026-12-05 18:27 CST, typed in the Mac lane's chat, Mac mail 28466eba7a04, on who the in service state reaches, option "Both (recommended). Gain: every session by default, or just this one when you say so. Lose: one more form to remember, build and test.":
"this"

Filed ruling: the in service state gets both reaches. It applies to every session by default. It applies to this session only when the owner asks for it. The 18:27 CST ruling stands on its own words. It is consistent with pick 84b (inbox entry fb-2157-4), which said every session.

What is ruled:

- The in service state is owner-granted. It turns a stale or reworked hook off.
- Scope: one guard rule or a whole hook file (question Q83, as the Sim Manager read it).
- Reach: every session by default, as pick 84b (inbox entry fb-2157-4) already said. This session only when the owner asks.
- It ends on an end word only (pick 84b, inbox entry fb-2157-4, as relayed).
- It is always in the owner's view (pick 84b, inbox entry fb-2157-4, as relayed). The form of the note is a plan pick of the Roles lane, not an owner ruling.
- The in service state is an exception to the line "An override covers only the session where the owner typed it" in decision `owner-override`, by the 18:27 CST ruling's "every session by default".

What is not ruled yet. These are plan picks of the Roles lane, not owner words. They are open:

- The form of the grant words.
- The never-list: rules that never go in service. Whether the in service state can turn off a rule under "Outside every override" in decision `owner-override` is open.
- Hooks that block without `refuse()`. How the in service state reaches them is open.
- The recent-refusal gate: whether an in service grant needs a recent refusal, as `override <rule-id>` does in decision `owner-override`.
- Whether an owner-typed in service lift counts as a safety hole. The 2026-10-18 15:34 CDT ruling in decision `owner-override` says an act that a typed override lets through is not a safety hole. Whether that covers an in service lift is open.

Not built. The build is a later PR, as follow-up `step:in-service-in-view`. The form of the visible note is a plan pick of the Roles lane, not an owner ruling.

Kind: build
Plan: docs/decisions/in-service.md#the-ruling (all)
