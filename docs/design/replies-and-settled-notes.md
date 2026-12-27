# replies-and-settled: notes

## Kept

The owner picked this mockup, A, the informed one: "stick to a" (owner, 2026-12-11 17:44 CST,
typed in the waiting-page lane's chat). It is the kept design for replies and settled items. The
blind pair is not kept.

Settled by the pick and by rulings:

- Items 1, 3, 4, 5 and 17: built as drawn. The owner picked the drawing.
- Item 14 (a settled item leaves with no press): follows the ruling that settled items leave the
  page once filed and read (owner, 17:28 CST, 2026-12-11, "agreed"). The drawn page does not settle
  an item on load. Item 14 keeps its "offer only" form.
- Item 15 (no counted limits): follows ruling `static-numbers-banned`, no static number limits
  anywhere (owner, 14:00 CST, 2026-12-11).

- Item 13 (no clear button): filed items he has read clear on their own. Owner, 17:51 CST,
  2026-12-11, typed in the waiting-page lane's chat: "i dont want to hit a button to clear filed
  they shd just be cleared".
- Item 16 (ask status): each status word shows once, as a group heading, option (b). Owner, 17:51
  CST, 2026-12-11, typed in the waiting-page lane's chat: "b".

No item is open.

Items not named above are not settled by this block.

Designer kind: informed. Mockup: `replies-and-settled.html`. The screen is the waiting
page (`skills/waiting-page/page.html`). The job: the owner never loses a reply, and settled items
leave the page. Sources: the owner's words of 2026-12-11 (15:07 to 16:57 CST, waiting-page lane
chat) as the brief quotes them; today's page read from `page.html` and the live renders of its
`Answered` and `Ask` sections. Everything the items below do not name stays as `page.html` draws it.

## Frame

- Sizes: `layout.py devices` prints "unknown" for this repo, so the page is drawn at the brief's
  sizes: phone 390 and laptop 1100, light and dark. The frame scrolls inside itself, so the Send
  bar and the Ask button sit at its foot as on the live page.
- Deep links: `#s=<state>&t=light|dark&w=390|1100`. States: `strip`, `strip-open`, `answered`,
  `answered-open`, `fab`, `fab-open`, `fab-sent`, `side-reply`, `asks`, `empty` and `unknown`.
  Each is a literal `<section data-state>` with one literal focus id `f-<state>`.
- Switches: `labels=off` hides the dashed Today and New labels; `chrome=off` hides the controls;
  `at=<id>` scrolls the frame to a part (`at=asks` for the Ask area); `hide=hint,cardline,nudge`
  hides options 4, 9 and 10 below (the Hide row has one checkbox each).
- Tokens: copied by value from `page.html` `:root`. The repo has no token file. No font link, so
  the page opens with no network; the font stacks fall back to the system font.
- Every tap works: strip rows open, close and mark unread; Evidence and Filed in open; Answered
  opens, and lists only filed items he has not read yet; the Ask button opens the sheet; Send ask
  goes to the sent state; an Ask entry opens and marks read.

## Design choices

1. Replies strip. A band at the top of the page, above the open tiers and the overview rail. It
   lists only replies he has not read, item replies and ask replies alike, one row each: the New
   mark, "No. 1057" or "Your ask", the title, the reply's first sentence with the session's name,
   and its age. With none unread it is absent. Gain: a reply lands where he looks first, whatever
   tier or section its item sits in. Loss: a second place shows a reply that Answered or Ask also
   shows. Departs from: `page.html`, where a card with a new reply opens in place in its own
   section (`replied`, the "New reply" mark; SKILL.md "Answered"). Owner grant: yes. Pick: keep.
2. A row opens in place, inside the strip: his pick in words, then the reply. Gain: he reads
   without losing his place. Loss: the strip grows while a row is open. Pick: keep.
3. Read on open. Opening a row marks it read (the mark turns hollow); the row stays until he
   presses Close or reloads; Mark unread puts it back. A row with words he typed in it and has not
   sent stays through both, until he sends or clears them (`strip-reply-notes.md` choice 7; owner,
   13:46 CST Dec 24, 2026, page card 1249). Options: (a) as drawn; (b) the row leaves at
   open, which loses it mid-read; (c) read only on a Mark read press, which costs one press per
   reply. Opening writes the same read mark Mark read writes today (`dismissed`, or the ask's
   `dismissed`). Owner grant: yes. Pick: (a).
4. The standing Ask button. One pill above the Send bar on every state. When a card is in view it
   reads "Ask about No. 1130": the card most in view in the scroll area, found as he scrolls. With
   no card in view it reads "Ask". The sheet's About row offers that item or "Nothing in
   particular". This needs a new ask field, `about` (an item number), which the page writes at
   Send. Gain: a side question keeps its subject without a box on each card (owner, 16:57 CST).
   Loss: the button covers a strip of content while he scrolls; the page keeps 72 px of room at
   its foot so the last line can clear it. Hide: Option 4. Owner grant: yes (new field). Pick: keep.
5. One home for writing an ask. The form leaves the Ask area and lives in the button's sheet. The
   Ask area keeps a "New ask" button that opens the same sheet. The sheet keeps both of today's
   acts, Add to list and Send ask, and Send ask stays off with its reason until he types.
   Departs from: `page.html` `form#askForm` in `section#asks`, `.btn.askgo` and `.btn.askadd`.
   Owner grant: yes. Pick: keep.
6. The session by name. Every ask line names "cs triage on the Mac", "waiting-page lane" or
   "batch runner", never a session id. Departs from: `page.html`, whose ask hint and waiting line
   print "(session <id>)". Pick: as the owner agreed.
7. After Send ask. The receipt sits in the bar above the Send row, where `page.html` `.sent`
   receipts sit: "Sent. cs triage on the Mac has your ask about No. 1130. The reply shows at the
   top of the page." with Undo, for today's undo window. Until the reply comes, the button reads
   "1 waiting" beside its label (a count the data gives), and the Ask area lists the ask as
   Waiting. Gain: the answer shows at the press and covers no card. Loss: the bar is one row
   taller for the undo window. Pick: keep.
8. Side reply arrives (`#s=side-reply`). It takes a row in the strip ("Your ask about No. 1130");
   the line on card 1130 takes the New mark and a "Read it" that opens the strip row; the Ask area
   lists it first as New reply. Pick: keep.
9. The ask line on its card. A side ask about an item shows one line on that item's card: the
   ask's words and "Waiting for cs triage", then the New mark when the reply lands. Gain: the
   follow-up sits with the question it is about. Loss: the card is one row taller. Hide: Option 9.
   Pick: keep.
10. Nudge in the bar. When a reply lands while the strip is out of view, the bar's status says
    "A reply came from cs triage" with "Read it", which scrolls up and focuses the strip. It shows
    once per reply and clears when the row is read. Gain: a reply that lands while he is deep in
    the page is still seen. Loss: it takes the bar's status line for that time. Hide: Option 10.
    Pick: keep.
11. Answered as one line. The section is one line: "Answered", a count such as "1 filed, 1 new
    reply", and an arrow. Only filed items he has not read yet are listed under it; a read one has
    cleared, and no button clears them. Each line says what he picked, in words, clamped to two
    lines; "Filed in" opens the step chip. No Mark read on each line. Departs from: `page.html`
    `section#tier-answered`, where each answer is a folded card (`.rline`) with its step chip,
    "Filed as your ruling" and its own Mark read (`.btn.dismiss`). Pick: as the owner agreed
    (owner, 16:57 CST Dec 11, 2026, "exactly").
12. Settled items leave. A filed item he has read clears on its own at the next load, with no
    button (owner, 17:51 CST Dec 11, 2026, typed in the waiting-page lane's chat: "i dont want to
    hit a button to clear filed they shd just be cleared"). Settled items leave the page once
    filed and read (owner, 17:28 CST, "agreed"). A read line never returns on reload (the
    `dismissed` rule today). The record of each stays in the repo, so the page keeps none. With
    nothing filed and unread the section is not drawn (`#s=side-reply` and `#s=empty`). Pick: keep.
13. No clear button. The item asked what the button that clears `Answered` says. There is no
    button: a filed item he has read clears on its own at the next load. The expanded Answered
    (`#s=answered-open`, focus `f-answered-open`) lists only filed items he has not read yet, and
    one plain line under the summary says read items clear on their own. Owner grant: yes. Pick:
    no button (owner, 17:51 CST Dec 11, 2026, typed in the waiting-page lane's chat: "i dont want
    to hit a button to clear filed they shd just be cleared").
14. Settle by itself (not drawn). A filed item with no unread reply could leave at the next load
    with no press at all. Gain: the pile never forms, and no button is needed.
    Loss: a filing he did not see on the page is never shown; the record holds it. Owner grant:
    yes. Pick: a filed and read item leaves the page (owner, 17:28 CST Dec 11, 2026, typed in the
    waiting-page lane's chat: "agreed").
15. No counted limits. The Ask area drops "Show 24 older asks" and "Show 18 read asks", and the
    "newest 3 answers already seen" rule. A read ask leaves at the next load, like an Answered
    line. Departs from: `page.html` `#askOlder`, `#askDismissed`; SKILL.md, the asks bullet on
    what the page shows. Owner grant: yes. Pick: keep.
16. Ask area rows. Each status word shows once, as a group heading: New reply, Waiting (Pending
    disc), or Read (hollow disc). New replies first, then Waiting, then Read; within each, newest
    first. A row carries only the shape of its group's word (`#s=asks`, focus `f-asks`). The title
    is the ask's first words, one line on a laptop and two on a phone; the second line names the
    session and the age. A row opens to the full ask and the reply. This keeps house rule
    `ux-label-once` (a status word shows once). Owner grant: yes. Pick: (b), the word once per
    group (owner, 17:51 CST Dec 11, 2026, typed in the waiting-page lane's chat: "b").
    The "You picked:" lead on each Answered line also repeats; `label_once.py` names it. It is the
    start of a sentence the owner asked for on each line, so it passes as a word in a sentence.
17. A reply leads with its decision. In the strip and the Ask area the reply's first line is the
    decision, in bold; the evidence sits behind "Evidence". This is a rule for the session that
    writes `reply`, not only a look: SKILL.md's `reply` bullet must say it. Owner grant: yes.
    Pick: keep.
18. No count in the tab title (owner, 16:57 CST, "no on this"). The browser tab stays "CNS".
19. Empty (`#s=empty`). Nothing waits, nothing unread, nothing settled: no strip and no Answered.
    One sentence, "All is well. Nothing waits on you.", and one control, the Ask button. The Ask
    area says "No ask is open." Pick: keep.
20. Read failed (`#s=unknown`). When a read of the store fails, one strip in the due colour says
    "Part of this page could not be read", with one sentence per part and Try again. With the questions
    unread and none drawn it says only that they are missing. With some drawn it says that a newer one
    may be missing. Unknown is not empty. Pick: keep. The mockup still draws
    the words of the replies read alone.

## Critique pass

Run as `impeccable critique`, single context: this designer has no agent tool, and its
snapshot step is outside the write scope. Detector findings and what changed:

21. Side-tab accent: the strip's 4 px green edge was flagged. Fixed: the strip now has a full
    green outline, the same shape as the New reply mark. The card's tier bar is also flagged; it
    is today's tier mark, kept by ruling (`waiting-card-combo-notes.md` item 21).
22. The ask receipt floated over the card's Send. Fixed: it moved into the bar (item 7).
23. "New reply" showed three times in `#s=side-reply`. Fixed: the card line and the bar nudge show
    the mark's shape; the word shows once, in the Ask area.
24. Aphoristic cadence on the withdrawn line. Fixed: "You withdrew it, so no pick was needed."
25. Cramped padding on the frame, the bar and the Ask area: false alarms. The header bar runs to
    the frame's edge by design, and the bar's row has 12 px and 16 px of inset.
26. Flat type scale (h1 18, h2 19): today's page scale, not changed here.

## Outside this design folder

- `skills/waiting-page/page.html`: the strip, the Ask button and sheet, Answered as one line, Mark
  all read, the Ask area rows, the bar receipt and nudge.
- `skills/waiting-page/SKILL.md`: the `about` ask field; read on open; no counted limits on asks;
  a reply leads with its decision.
