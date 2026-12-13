# card-shrink: notes

Designer kind: informed. Screen: the question card of `skills/waiting-page/page.html` at
`build/page-cue` 11c573b8 (`buildCard`, `threadEl`, `sendRow` parts, `readyText`, `noSendWhy`,
`readyFits`). Owner, 14:00 CST Dec 11, 2026: evidence sits behind a tap, and card words get much
shorter, with no counted limits ("love it" to the shrink list).

Mockup: `docs/design/card-shrink.html`. It draws with page.html's own `<style>` (lines 8 to 1160 at
11c573b8) plus the new rules. Colour and type are unchanged.

Data: the real waiting page, `waiting/` on `origin/roadmap` at aa62ce2f10 (export 22:08 CST Dec 11):
all 45 open items and the 4 closed items with the longest threads (1086, 1076, 1030, 1057). Words as
stored. Left out: `owner` (a session or account id) and `port`. Ages read as at the export time. The
only made-up state is a sample press of the recommended option on the first card, labelled as such.
Scanned before commit: no e-mail, key, token, password, UUID or home path in the embedded data.

- States: `#s=closed` (earlier reply folded), `#s=open` (earlier reply opened), `#s=today` (page-cue words, for comparison).
- Sizes: `&w=all|390|954|1280`. Themes: `&t=light|dark`. Labels: `&lab=off`. One or a few items: `&items=1109,1049`.
- Cull: `&keep=sweep,stack,rows,order,since,ask,once,behind,phrases,chips,sent,activity,reply,ready,send,box,due,hints,dest,pill,fold` puts back today's words for each named group.
  Each Keep button in the toolbar does the same for one group.
- Sizes: phone 390, laptop 954 (the owner's width) and wide 1280. `layout.py devices` prints `unknown` for this repo.

## Choices

1. **The newest reply never folds; each earlier reply clamps to its first 3 lines, measured, not counted.**
   Ruled by the owner, 14:40 CST Dec 11: the newest triage reply shows in full, however long, with no
   Show more. An earlier reply (`pastRows`) shows 3 lines, and Show more draws only when its text is
   taller than that. Today the newest reply clamps when over 220 characters (`threadEl`,
   `const long = rp.length > 220`), and an earlier reply never clamps. Drawn on No. 41: a long earlier
   reply folded (`#s=closed`) and opened (`#s=open`), and a long newest reply in full.
   Gain: the answer he must act on is never one tap away; old replies take 3 lines each. Loss: a long
   newest reply makes a tall card; the page measures each earlier reply after it draws (one
   `scrollHeight` read per reply). Departs from: `skills/waiting-page/SKILL.md` line 155 ("A reply over
   220 characters folds to three lines"). Owner grant: yes (ruled 14:40 CST Dec 11; the spec line still changes).
2. **The button reads Show more and Show less.** Was "More of the reply" and "Less" (`threadEl`).
   Gain: the words the owner used; one name for one act. Its screen-reader name keeps the target:
   `aria-controls` the reply, and a hidden " of triage's earlier reply on No. N".
   Loss: none seen. Pick: yes.
3. **Show more is 44 px tall on a touch screen.** Today `.morebtn` is 32 px (page.html line 154), under
   the 44 px touch floor in `docs/design/a11y.md`. The new rule covers the reply's button, the earlier-messages
   button and Details, on `pointer: coarse` only. Gain: meets the floor. Loss: 12 px more height per button on a phone. Pick: yes.
4. **The card's own words are cut (table below).** Gain: a card reads in fewer words; the due line and
   ready line fit one row at 390 where today they wrap. Loss: a few words of context, named per row.
   Pick: yes. Owner grant: yes for the rows marked "spec", which change `skills/waiting-page/SKILL.md` text.
5. **The ready line says nothing while None of these waits for its note.** Today it says "Say what you
   want instead.", the box's placeholder says the same, and the box's line says "Needed: None of these
   sends only with a note." Shrunk: the box's line says "Needs a note." once; the ready line is blank.
   Gain: one message, not three. Loss: the `aria-live` ready line no longer announces the need; the box's
   `aria-describedby` still does. Pick: yes.
6. **The add time moves from the Lands-in line to the age.** "Lands in X. Added Dec 9, 10:12 CST."
   becomes "Lands in X.". The top row's "waited 2 days" becomes a quiet button (dotted underline). Hover,
   keyboard focus or a tap shows "Added Dec 9, 10:12 CST" over it, in the shape of the Send reason
   (`.csend-why`); a second tap hides it. `aria-describedby` names it for a screen reader. 44 px tall on touch.
   Gain: the age says it once, and a phone reaches the time by tap. Loss: the time needs one act. Pick: yes.

7. **Options with no pictures are rows, not cards.** Owner, 14:24 CST Dec 11: "I've decided I want
   question options as rows rather than the columns we run now"; 15:25 CST Dec 12: rows when there are
   no mockups. What: `.opts` without `pics` gets class `rows`: one list in the thread's frame (1 px
   `--line` border, `--surface` ground, `--r` radius), one full-width row per option, a 1 px divider
   between rows, no box per option and no columns. At 390 a row stacks: letter and name with the star
   at the right, then how, then gain and lose. From a 40rem list width a row reads across: letter and
   name (10 to 14rem), then how over gain and lose side by side, then the star. Picked: `--acc-soft`
   ground, a 4 px accent bar on the left edge and the filled letter or tick. The row stays the `<label>`
   (ranked: the label stretched over the row, `.opt.ranked > label.head::after`), so a press anywhere
   picks it. Multi rows (No. 38) and ranked rows (No. 36, Up and Down at the row's right; at 390 under
   the trade) take the same form. Options with pictures keep today's side-by-side cards (`.opts.pics`,
   not drawn: no sample has pictures). Builder: in `buildCard`, add `rows` to the `.opts` class when
   `!hasPics(it)`; the CSS is the "Options with no pictures are rows" block in the mockup's `#newcss`.
   Gain: one scan line per option, about 30% less height at 390 (no per-card padding and gaps), and the
   list reads like the thread under it. Loss: at 1280 three options no longer sit side by side for a
   glance across. An unticked ranked row keeps the room of its hidden Up and Down (`.rank.gone`), so a
   tick moves nothing; at 390 that shows as a blank band under the row. Pick: yes.
   Departs from: page.html `.opts` and `.opt` (side-by-side cards, lines 166 to 244 at 11c573b8).

8. **The thread runs newest first; the box he writes in stays last.** Owner, Dec 11: "agreed". Group
   `order`. Today `threadEl` lists oldest first. Gain: the newest message is the first one read. Loss:
   a reader who scrolls down reads back in time. Pick: yes.
9. **No fold by count: what came since he last looked or sent stays open; only older messages fold.**
   Owner, Dec 11: "oh great idea. agreed." Group `since`. Today more than 3 messages fold to the last 2
   (`threadEl`, `msgs.length > 3`). The fold reads "Show N earlier" and sits under the open messages.
   No. 33: three messages before his last Send fold, the reply since stays open. Sits with choice 1: the
   newest reply never folds, and an earlier long reply clamps at 3 lines. Loss: his own last message
   folds with the rest. Needs: the time he last looked, which the page has (`VISIT`, `state.sendAt`). Pick: yes.
10. **Each card opens with a short question written on the latest reply.** Owner, Dec 11: "yeah this
    seems like the right direction". Group `ask`. A line in 17 px semibold under the title, before the
    reply and context, such as "Keep a store per session?". No stored reply has one, so with real data
    nothing draws (see Where real data broke it). Needs a new field the writer sets with a reply (named `ask` here). Owner grant: yes (new item
    field; guard `item-field-rendered` and `itemFields`). Pick: yes.
11. **What changed leads through the short question; the newest reply stays in the thread.** Owner, Dec 8,
    "Shrinking without counting": "love it"; Dec 12, 16:05 CST, on the lead reply above the options: "Why's
    it gotten so much whitespace too". Only the short question (choice 10) sits at the top. The newest
    reply stays under the choices with the rest of the thread, as `buildCard` draws it (Dec 9 ruling, "the
    back-and-forth with triage sits under the choices", waiting-card-combo-notes ruling 2): newest first
    (choice 8), open in full (choices 1 and 9). Gain: no second reply frame above the options, so the
    top of the card is the title, the question and the context; one thread in one place. Loss: a long new
    reply sits below the options, so with no short question (all 45 items today) he reads the options
    before the reply that may change them. Pick: yes.
12. **Say each fact once.** Same "love it", Dec 8. Group `once`. The Recommended line keeps the letter
    and the why; the name is on the row with the star. The ready line names the pick by letter ("Ready:
    B."). The "stops 2" chip goes when the holds line says it. Loss: "Ready: B." needs a glance up to
    the row. Pick: yes.
13. **Decision words first; names, files and clock times behind a tap.** Same "love it", Dec 8. Group
    `behind`. Due reads "Due in 2 days" with the clock time on tap; holds reads "Stops PR #4611" (its
    `stops` list) with the holds sentence on tap; each thread message shows the writer's name, with its time on tap; "Lands in X"
    moves into Details. Each tap target is the dotted-underline `.age` button, with a 44 px hit area
    on touch that does not grow the line. "No. N" and "goes with No. N" stay: he answers by number.
    Loss: a clock time costs one tap. Pick: yes.
14. **Options as short parallel phrases, one gain and one loss each.** Same "love it", Dec 8. Group
    `phrases`. Names go from sentences to a few words. Real names are sentences and no short name is
    stored, so with real data nothing changes (see Where real data broke it). This is a writer rule (the question form) more than a page
    rule; the page draws what the writer sends. Pick: yes.
15. **On a phone, no run of number chips before the first question.** Same "love it", Dec 8. Group
    `chips`. At 960 px and under (the rail above the list) it keeps its progress and one line of tier heads, and drops `.chips-n`. At 1280 the
    chips stay in the side rail. Pick: yes.
16. **A sent item is one line, "Sent", not an Answered card.** As `replies-and-settled-notes` item 11
    (owner, 16:57 CST Dec 11, "exactly"), on `origin/design/replies-and-settled-kept`. Group `sent`. The
    line: Sent (or Closed), the number, the title cut to one line, a chevron; a tap opens his pick, note and reply. The
    "Answered" section head goes. Pick: yes.
17. **Tier heads say "then latest activity".** Group `activity`. "Most stopped work first, then
    nearest deadline, then newest." becomes "..., then latest activity." in each tier. Departs from:
    page.html `TIER_KEY_PLAIN`. Pick: yes.

18. **The writer's name sits on its own line above the text, in every comment row, at every width.** Owner,
    16:05 CST Dec 12, on a wide screenshot of the lead reply: "Why's it gotten so much whitespace too". Group
    `stack`. Cause: from a 34rem thread the page gives the name an 11.5rem column (page.html `@container
    thread (min-width: 34rem) .msgrow`), so "Triage" leaves a tall empty strip beside a long reply. Gain:
    the text takes the full width and the strip goes. Loss: one more line per message at 1280. Pick: yes.
19. **Spacing and wrapping sweep.** Owner, 16:05 CST Dec 12: "The spacing / wrappings are a fucking mess".
    Group `sweep`, plus fixes inside `rows`, `chips` and `ready`. With the design review of c46c46222f:
    - One left edge: an option row stacks name, how, then gain over lose at every width, so its text starts
      where a reply's does. Gain and lose never sit in two narrow columns. Up and Down take no room until ticked.
    - One reading column: the card list is capped at 50rem, about 75ch (below 960 px the rail above it
      too), and every box and run of text fills the card, with no cap of its own. No strip sits right of
      anything. `text-wrap: pretty` keeps a last word from sitting alone.
    - The recommended star sits inline after the option's name; no column is kept for it.
    - One left edge at every width: the number and the facts share the top row, and the title runs
      under them from the card's padding. "Why here:" never wraps inside itself. A closed line's title
      wraps, never cut; on a phone it takes its own line. The star stays with the name's last word. A thread with no messages draws only the box he writes in, with no frame around it.
    - The age tip is at most 32ch wide and takes no room until opened, so a phone never pans sideways.
    - The ready line and Send are one unit at the row's end and never wrap inside; when they do not fit
      beside None of these and Park, those take the line above. An empty ready line keeps no room.
      Loss: on a phone the row can wrap when he picks. Departs from: `readyFits` holding room.
    - A phone card: number and facts share the top row; the title runs the full width under them.
    - A rail above the list (960 px and under) has no chips: one line, "Blocking 1 · Whenever 44".
    - The options list no longer clips (no `overflow: hidden`). Labels in the mockup sit in room above
      what they mark, never over it.
    Gain: no empty columns, no one-word lines, one edge. Loss: option rows are taller at 1280. Pick: yes.

Kept as is, by choice: "Your turn" and "New reply" (owner rulings and ux-label-once), "Recommended:",
"Why here:", "Details" and "Hide details", "Waiting on:", "Departs from:" (a ruled line), "Goes to:",
"None of these", "Park", "Mark done", "Send", "Change", "You", "Triage", "Note:", "stops N", "about N min",
"waited N days", "goes with No. N", "Stands alone". Each is 1 to 3 words already or a ruled term.

## Where real data broke it

Cause: **design** (this mockup or the page), **field** (the data has no field for it), **writer** (how Triage writes).

| Item | What broke | Cause |
|---|---|---|
| all 45 | No reply carries a short question, so choice 10 draws nothing on any card. | field |
| all 45 | Option names are sentences (up to 22 words, No. 1115; 21, No. 1108). Choice 14 has no short name to show, so a row's name wraps to 4 lines at 390. | field, writer |
| 1109, 1045 | Every option's how repeats the same 70-word Part A, so two rows read alike for 12 lines each at 390. | writer |
| 1109, 1049, 1005 | The page shows the Goal and Problem lines in full (question form). Real Problem lines run 75 to 85 words: 15 lines at 390 before the options. | design, writer |
| 1014, 1040 | The newest reply never folds (ruling 14:40 CST Dec 11). No. 1040's is 1517 characters, No. 1014's 1162: 30 or more lines at 390, under the options. | design (ruling), writer |
| 1049 | Stored thread order is not time order: an entry from Dec 10 sits before one from Dec 7. Today's page draws stored order. Shrunk sorts by each message's time. | writer |
| 1049, 1109, and 11 more | 13 items hold some earlier replies as bare strings with no time. The page drops them without a word (`earlierOf`), so those replies never show. Drawn as the page does: gone. | writer |
| all | "Since you last looked" needs his last visit, which lives in his browser. The data has only his last Send, so the fold uses that. | field |
| all 45 | No item has `by`, so Upcoming is empty and not drawn. 44 sit in Whenever. Every item has a rank, so the tier lines are the page's ranked ones ("Triage's order first, ..."), and "latest activity" only breaks ties. | field |
| all 45 | No item has `ranked`, so no ranked rows draw anywhere; the ranked-row rules are CSS only, not seen with real data. | data state |
| 1005 | It is in group `pr-tagging-one-rule`, the only open member; no group head is drawn here. | design (mockup gap) |
| asks | 2 open asks exist; the mockup does not draw the asks part of the page. | design (mockup gap) |
| 32 of 45 | Each has a saved answer in `waiting/answers`, 31 with a filed receipt. None is newer than its item's reply (checked: answer `at` against `replied`), so none waits on Triage. The page's own rules (`savedOf`, `superseded`, `filedFor`, `staleAnswer`) may still draw some as saved cards or routed lines; the mockup draws all 45 as open cards and does not port those rules. The rail's "0 of 45 sent" is the mockup's, not read. | design (mockup gap) |
| 1109 | Holds is one sentence plus `stops: ["PR #4611"]`. No lane names exist, so "Stops 2 lanes" from the sample becomes "Stops PR #4611" with the sentence on tap. | field |
| rail | 45 chips. At 954 the rail sits above the list, so 44 chips came before the first question, not only on a phone. Fixed: no chips at 960 px and under. | design |
| 1014, 1045, 1108 | `short` is longer than 24 characters, so the chip falls back to the full title, cut. | writer |
| closed | 378 closed lines: 204 unread draw in the Answered list, 174 more behind "Show 174 read items". The mockup draws 4 and says so. | design |
| closed | No open item waits on Triage at export (checked as above), so "Sent" never draws; the one-line form shows only closed items, so it reads "Closed". | data state |
| 1086 | A closed line opens to the last answer and reply only (`lineEl`); its 12-message thread never shows. Shrunk opens the thread, folded by the same rule as a card. | design |
| 1174 | Its Waiting on line, behind Details, names "session local_ebb70094": the writer put a session id in `context`. Kept as stored. | writer |
| closed | `owner` holds a session id or account id, and the opened line prints "Reply from " + owner. | field (page bug) |

## Strings, old then new

Drawn in the mockup:

| Group | Old | New |
|---|---|---|
| reply | More of the reply (newest reply) | (none: the newest reply shows in full) |
| reply | (none: an earlier reply never folded) | Show more / Show less (earlier reply) |
| ready | Ready to send: B, your choice. | Ready: B. |
| ready | Ready to send: A, C, your order. | Ready: A, C, in order. |
| ready | Ready to send: A and C, your choice. | Ready: A and C. |
| ready | Ready to send: none of these. | Ready: none of these. |
| ready | Ready to send: none of these, with your note. (readyFits) | Ready: none of these, with your note. |
| ready | Ready to send: note, not done. | Ready: note, not done. |
| ready | Say what you want instead. (ready line) | (blank; see choice 5) |
| send | Nothing to send yet: pick an answer or write a comment. | Pick or comment first. |
| send | Nothing to send yet: press Mark done or write a comment. | Mark done or comment first. |
| send | Nothing to send yet: None of these needs a note. | Add a note first. |
| box | Comment or ask triage (placeholder) | Comment |
| box | Reply to triage (placeholder) | Reply |
| box | Say what you want instead. (placeholder) | What instead? |
| box | Needed: None of these sends only with a note. | Needs a note. |
| due | Answer by Dec 14, 17:00 CST, 2 days from now. | Due Dec 14, 17:00 CST, in 2 days. |
| hints | Tick any that apply. | Tick any. |
| hints | ≠ marks what sets an option apart. | ≠ what differs. |
| hints | Goes against your ruling: a repo changes to fit a shared tool, never the tool to fit a repo | Against your ruling: change the repo, not the shared tool |
| dest | Lands in X. Added Dec 9, 10:12 CST. | Lands in X. (spec: none) |
| pill | Filing pending, sent Dec 12, 11:05 CST | Sent Dec 12, 11:05 CST (spec, lines 220 and 261) |
| fold | Show 2 earlier messages | Show 2 earlier |
| fold | Show only the last 2 | Hide earlier |
| fold | Show your note and the reply / Hide your note and the reply | Show note and reply / Hide note and reply |

Not drawn; same rule, for the builder:

| Group | Old | New |
|---|---|---|
| ready | Ready to send: park. / Ready to send: done. / Ready to send: your comment. | Ready: park. / Ready: done. / Ready: comment. |
| ready | This item cannot be sent. | Cannot be sent. |
| send | Nothing to send yet: this item cannot be sent. | Cannot be sent. |
| due | Answer was due Dec 9, 17:00 CST, 3 hours ago. | Overdue since Dec 9, 17:00 CST. |
| pill | Answered, filing pending <time> | Sent <time> (spec, lines 219 and 263) |
| pill | Answered, filed in X <time> | Filed in X <time> (spec, lines 219 and 263) |
| fold | Show your note, your last answer and the reply (any list of parts) | Show note, last answer and reply: drop "your" and "the" |
| fold | Show the 3 options / Hide the options; Show the 3 steps / Hide the steps | Show 3 options / Hide options; Show 3 steps / Hide steps |
| fold | Stays open: your answer is ready | Stays open: answer ready |
| misc | Outside your filter: X | Outside filter: X |
| misc | Not placed. Its place in this list is a guess until the page writer adds: | Not placed. Missing: |
| misc | This item carries a field the page does not draw. | A field here is not shown. |
| misc | title on No.: "Item number: the stable number you answer by; not a database id. From X" | "No. N, from X" |

Not cards, so left alone: the tier key lines ("Most stopped work first, ..."), the bottom bar, the rail
and the Ask box.

## For the builder

- `skills/waiting-page/tests/page.test.mjs` asserts many of the old strings ("More of the reply" 19 times,
  "Filing pending, sent" 8 times, the ready line pattern `, your choice.`). Those tests are statements of
  the old words: remold them to the new words, red then green.
- `readyFits` must carry the new words, or the room it holds no longer matches the line.
- `SKILL.md` lines 155, 219, 220, 261 and 263 name old words; they change with this.

## Input Needed

- Choice 1 rewrites SKILL.md line 155 to the 14:40 CST Dec 11 ruling: newest reply in full, earlier replies fold after 3 lines. Owner grant: yes.
- Choice 4, the pill rows marked "spec". Owner grant: yes.
- Choice 10, the short question, needs a new item field. Owner grant: yes.
- Choice 19, the ready line no longer holds room for its longest form (`readyFits`); a pick can wrap the Send row on a phone. Owner grant: yes.
- Real data: the newest-reply ruling (choice 1) meets 1000 to 1500 character replies (Nos. 1014, 1040). Keep it, or fold a newest reply past some height? Owner grant: yes.
- Choice 7, options as rows, changes the waiting-page skill's option layout. Owner grant: yes (asked 14:24 CST Dec 11; the spec text still changes).
