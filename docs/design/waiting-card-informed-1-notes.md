# Question cards and their order: design notes

Designer kind: informed. Designer: waiting-card-informed-1.
Mockup: `docs/design/waiting-card-informed-1.html`. Screen: `skills/waiting-page/page.html` (main after #4439, the last page change).
Tokens: the page's own `:root` sets, light and dark. Sizes: Mac desktop at 1440, phone at 390. The layout reads its stage's
width with container queries, so `w=390` draws the phone inside a desktop window.

Deep links (hash, combine with `&`):

- States: `#s=main` (default), `#s=picked`, `#s=none`, `#s=details`, `#s=empty`,
  `#s=order-rule`, `#s=order-writer`, `#s=order-pin`.
- Theme: `t=light`, `t=dark` (default: `prefers-color-scheme`). Width: `w=390`. Labels off: `lab=off`.
  Page only, without the mockup panels: `kit=off`. Card choices: `stake=line|top`, `note=open|fold`.
- Each option has a Hide control; `hide=<name>,...` holds the hidden ones.

The order options are named, never lettered. The A, B, C keys inside the sample cards are the page's own option keys, not answer keys for this item.

Waiting-page focus, one item per order option, each in its own state:

| Order option | State | `focus` |
|---|---|---|
| The page ranks by a fixed rule | `#s=order-rule` | `#order-rule` |
| The writer ranks every item | `#s=order-writer` | `#order-writer` |
| You pin, then the fixed rule | `#s=order-pin` | `#order-pin` |

Each box is about 360 px wide and lists the same seven items in a different order, so no two pictures match.
The three boxes are static HTML with `id` and `data-state`, so the page's check (`drawsState` in `page.html`) and the focus find them without running the script.
The other states (`main`, `picked`, `none`, `details`, `empty`) are reviewer links only and carry no `data-state`.

## Card

1. **Part order: the answer first.** Top row, title, stake line, earlier note, options (or a task's steps), the answer row, note, then Details, folded.
   Today `buildCard` draws: top row, title, Why here or Not placed, stake lines, Waiting on, last answer and reply, full context, ref, Recommended line, options, answer row, note, Lands in.
   Gain: on the sample Blocking card the options start about 260 px below the title, against about 580 px today (read off this lane's 1440 px renders of the mockup and of today's page with a stub database, 1 sample each).
   Loss: the context sits one click away. Pick: as drawn. Owner approved, 18:40 CST Dec 6.
2. **Plain title.** The page draws the writer's `title` as is, with no prefix. The number stays in the top row, as today (`buildCard`, `.top .num`).
   Gain: the title reads as one sentence. Loss: none on the page.
   Ambiguity: if "plain title" means the writer's wording, the page cannot enforce it. That needs a line in `skills/waiting-page/SKILL.md` "The database", `title` (outside my scope). The sample titles show plain wording.
3. **What the answer stops.** Option "A line under the title" (my pick): the `holds` text on today's solid bar, now with no label word, since the top row already says "stops 3".
   Option "The top row only": the top row reads "stops 3: <holds>", and the bar goes. Gain: about 40 px less. Loss: the strongest stake signal on the page gets weaker.
   Pick: the line. A due item keeps its line too, shortened to "Answer by <time>.", because the top row already says "due in 20 hours".
4. **Earlier note in one line.** `lastAnswer` shows as one cut line: "You, <date>: <choice>, "<note>"", with a "Show all" control.
   `reply` stays in full under it, because the new answer rests on it. The "New reply" mark stays in the top row (`newReply`, `replyMark`).
   Gain: the old answer stops pushing the options down. Loss: a long note shows only its first words until the owner opens it. Pick: as drawn. A reply over 220 characters keeps today's fold to three lines.
5. **Recommended on its option card.** The separate line (`recLine`, `.recline`) goes away. The starred card carries one gold block at its foot: a star, "Recommended.", and `why`.
   The block sits at the foot, so the option heads line up across cards for comparison. Nothing is preselected: every card has the same edge until a tap (`#s=picked`).
   On a phone the cards stack, so there are no heads to line up: the block leads its card, under any picture.
   Gain: one mark, one place (`ux-label-once`). Loss: the block moves between sizes. Pick: as drawn (decision `page-never-preselects` holds).
6. **Details, folded.** One closed disclosure at the card's foot. Its summary shows the first line of the context, so the owner can tell if he needs it.
   It holds: context, Departs from, Waiting on, About (`ref`), Lands in (`home`), From (`owner`), Repo, Added, Checked with (`checked_with`, when set) and the writer's `rankWhy` (when set).
   Gain: the card is the question and its answer. Loss: "Waiting on" is no longer its own line.
   Departs from: `skills/waiting-page/SKILL.md` "The database", "the page draws it as its own line" (`splitWait`, `.waitline` in `buildCard`). The approval of "details folded" may cover it; the sentence needs a builder edit. **Owner grant: yes**.
7. **Note box.** Option "Always open, one line" (my pick): a one-line box that grows, as today but 44 px high.
   Option "Behind an Add a note button": the box shows on a press. "None of these" always opens it and marks it needed (`#s=none`).
   Gain of the fold: about 70 px less per card. Loss: one more press, and a note is the owner's main way to talk back. Pick: open.
8. **Task card.** Same order: the steps, the command disclosures with Copy (today's form), links, then Mark done, Park and the note. "Why yours" moves into Details, because it is the session's proof, not the owner's act.
   `minutes` stays in the top row.
9. **Group.** The group frame keeps its title and `why`. The frame head carries the order reason once, and its members show none. That matches today's rule that a member shows no `stops` (`buildCard`, the comment above `stopsMark`).
10. **Picture options** (`look: true`, `designs`). The picture stays at the top of its option card, at card width (`.opic`, today's place). The sample's No. 918 draws one per option.
    The check at write (decision `page-item-design`) still measures that same box, at 390 px.

## Order

11. **Who sets priority, and what it ranks by.** My pick: "The page ranks by a fixed rule".
    Tiers stay, from the fields the page already reads (`tierOf`). Inside a tier: Blocking by what the answer stops (`byStops`, the group's union), then newest. Upcoming by nearest deadline, then newest. Whenever: decisions first, then newest.
    The writer's `rank` breaks a tie only, before age. An item that arrives after load still sorts first in its tier, as today (`isArrival`).
    The card's top row says why it sits there, with the tier's shape: "stops 3", "due in 20 hours", "a task, after decisions".
    Gain: every item is placed the moment it is written. The reason is true by construction, and the writer has no ranking chore.
    Loss: the writer can no longer lift one item above another with more stops in the same tier.
    Other options, both drawn:
    - "The writer ranks every item" (today, `keys` in `sorted`): new before asked before, then stops or rank, with "Not placed" on each unranked card. Gain: a human judgement can lead. Loss: most cards carry a warning until the writer places them, and the order changes when the owner sends.
    - "You pin, then the fixed rule": a Pin control on each card puts it in a "Pinned by you" section on top. Gain: the owner sets what matters most to him. Loss: one more control per card, a new stored field, and pins that go stale.
    Departs from: `page.html` `sorted`, `keys` (rank leads in Upcoming and Whenever), and `SKILL.md` "The database", the `rank` paragraph. **Owner grant: yes**.
12. **New before asked before is no longer a split.** Today `part()` in `sorted` puts every unseen item above every seen one, so a new item that stops 1 sits above a seen one that stops 3 (sample: No. 921 over No. 912).
    New: importance decides, and the "Asked before" divider goes. An arrival after load still goes first.
    Gain: what stops the most work stays on top. Loss: a card the owner saw last visit no longer drops below the new ones.
    Departs from: `sorted`, `part`; SKILL.md "Inside a tier, new items come first, then seen ones". **Owner grant: yes**.
13. **The "Not placed" box goes.** The page places every item itself, so the per-card warning (`placementProblem`, `.status.unplaced`) has nothing to warn about.
    `rankWhy` moves into Details. The top row's reason replaces the "Why here" line (`.whyhere`).
    Departs from: `placementProblem` and the writer's duty to set `rank` and `rankWhy` on every item. **Owner grant: yes**.
14. **Tier word once.** The section head says Blocking, Upcoming or Whenever. The rail shows the shape and a count, with the word for screen readers only, and cards show the shape only.
    Today the rail head (`.ov-head`) and the section head both say the word (`ux-label-once`).
    Gain: one showing per word. Loss: a first-time reader of the rail learns the shapes from the list.
15. **Phone.** The rail becomes one row of shapes and number chips, 44 px high for touch (today's `.nchip` coarse size). Options stack. The send bar stays at the foot, in thumb reach.
    The mockup draws the send bar at the stage's foot, so a full-page shot shows it once. The page keeps it fixed to the viewport, as today.

## Every field stays reachable

Fields from `itemFields` in `page.html`. "As today" means this mockup does not change it.

| Field | Where |
|---|---|
| `n` | top row |
| `kind` | the card's body: options or steps |
| `title` | title |
| `short` | rail row |
| `added` | top row ("waited"), Details (Added) |
| `holds` | stake line |
| `stops` | top row reason; order |
| `by` | stake line; top row reason; order |
| `rank` | order (tie-break) |
| `rankWhy` | Details |
| `alone` | top row ("Stands alone") |
| `group` | group frame |
| `context` | Details: Context, Departs from, Waiting on |
| `ref`, `home`, `owner`, `repo` | Details (`repo` also top row when it is not this page's repo, as today) |
| `checked_with` | Details (sample: No. 924). Today the page lists it and draws nothing |
| `options` (`note`, `links`, `differs`, `widens`) | option card, as today |
| `recommended`, `pick`, `why` | the starred card's foot |
| `multi`, `ranked` | checkboxes and order, as today |
| `look`, `designs` | option card picture, as today |
| `steps`, `links`, `command`, `minutes` | task body; `minutes` in top row |
| `lastAnswer` | earlier line |
| `reply` | reply box |
| `replied` | "New reply" mark |
| `lane`, `waits` | top row "waits on", as today |
| `port` | as today |
| `status`, `closed`, `dismissed`, `arbiter`, `ruled` | the Answered and Arbiter rulings sections, as today |
| `holdsLane`, `stands`, `shown` | never drawn, as today |

`id` is the key, as today. The sample draws no `multi`, `ranked`, `lane`, `waits` or ruling card. Their parts keep today's form.
