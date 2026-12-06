# Answered returns: design notes

Step answered-returns-waiting-question. Mockup: `answered-returns.html`. Informed designer. Drawn from
`skills/waiting-page/page.html` at 07ca2abc72; its whole style block is copied in, and the change adds no CSS.
Sizes: 360, 390 and 1280 (the device list prints `unknown`, so 1280 is the desktop width earlier page mockups
use). Themes: light and dark. Deep links: `#s=owed|today|none-plain|none-ask&w=360|390|1280&t=light|dark`;
add `&bare=1` for the screen alone at the window's width, and `&lab=off` to hide the sample labels.

Sample case: No. 41 holds answers/41, "None of these" with a note (stale_pages.py `asks_question` is true for
it). The writer's `replied` is later than that answer's `at`, and the reply asks again with new options.

1. **The owed-again card goes back to its tier.** It draws as an open card (`buildCard` open path, `.card.calm`),
   placed by the tier's own sort (`sorted`, `keys.calm`). It has an answers record, so it is never seen
   (`freezeSeen`, `old`) and sits above any seen divider. Gain: the owner never hunts in Answered. Loss: none
   seen. Pick: yes. Departs from: SKILL.md "a reply that arrives opens a card in place"; here a reply that asks
   again moves the card to its tier (plan, Departures).
2. **Its top row.** `No. 41`, then the New reply mark with its words (`replyMark`, `REPLY_WORDS`; it is the first
   mark on the screen), then the waited time (`waited`). No `.ans` pill and no `.answered` class. Gain: the
   card reads as owed at a glance. Loss: none. Pick: yes.
3. **"Your last answer" in the thread.** The superseded record draws with `lastAnswerEl` markup inside
   `threadEl`'s `.thread`: the `.lhead` "Your last answer, <time>", the `b` "None of these.", the `.rnote` note,
   then `p.ctx.reply`. The order is today's `threadEl` order. Gain: he sees what he said and what came back,
   in one panel. Loss: none. Pick: yes.
4. **The options open with nothing chosen.** The `opts` radiogroup is drawn fresh, and None of these and
   Park are unpressed (`eff`: the page never preselects, owner 13:04 CST Nov 13). Gain: no stale pick goes out
   by mistake. Loss: one press if his answer is the same. Pick: yes.
5. **The rail chip is plain.** The chip is a `.nchip` with no `sent` class, in its tier's `ov-tier` row, with an
   aria-label ending ", open" (`renderRail`, `chip`). Today it is `.nchip.sent` with the hollow ring, in the
   Answered row. At 960 px and below the rail sits above the list, so on a phone this chip shows first. Pick:
   yes.
6. **The counts agree.** The tab count (`qCount`), the tier `.ct`, the rail tier `.ct`, the rail's "2 of 3 sent"
   and the bar's "1 stays open." all count No. 41 as open (`isAnswered` is false). Today the bar says "All
   answered.", which is false. Pick: yes.
7. **"Nothing on this page waits on you" shows only when no item waits.** The `.empty` box, with today's words,
   draws at the list's top when no tier holds an item, above Answered. With an owed-again item it does not
   show. The loading and `db === false` lines keep their place ahead of it (`renderList`). Departs from:
   `renderList` shows the sentence only when the page has no item at all (`!state.items.length`). Pick: yes.
8. **The sentence with or without an Ask link.** Option "sentence only" keeps today's words. Option "sentence
   and Ask link" adds a link "Write an ask" inside the `.empty` box, for the control that house rule
   ux-unknown-is-not-empty asks of an empty state. Build it as `askRailRow` builds its head: `href: "#asks"`
   with an onclick that calls `e.preventDefault()` and `jump("asks")`. Gain of the link: the rule holds.
   Loss: a second way to the Ask section beside the rail's Ask row. Pick: sentence and Ask link. Both carry
   id `empty-top`, and each has a hide control. Departs from: `renderList`'s empty line, which has no control
   today. Owner grant: yes (a new control on the page).

Not drawn: a task item. A task owed again draws the same way, with steps, Mark done and Park in place of the
options (`buildCard` task path).
