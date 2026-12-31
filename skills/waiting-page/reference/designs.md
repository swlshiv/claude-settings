# Designs

Read this when an option needs a mockup picture, or when a design is added to an item.

## Add a design

A question about how something looks carries one design per option. The owner picks by looking, so
a link to a folder, a repo, a file or another artifact does not count. The Designs tab pages through
every mockup whose question is open. Each option's picture sits at the top of its
own option card. A tap on an option's picture opens the viewer, on the picture's `focus` when it has one. A tap on the rest of the card
picks the option. A "View" control, 40px or more high, sits in a row under the picture. It never covers the picture. A design that no option names shows at the front
of the item, before the options. An option that names a design (`design`) which the item does not
carry shows a warning line in its card in place of the picture.
A picture keeps its drawn colours in the page's dark theme.

Each option gets its own mockup, drawn in that option's state. Two options never show the same picture with the same `focus`.
The page refuses an item where they do, or where a `focus` finds nothing.
The guard runs `check_designs.mjs` on the published page at each item write that carries a design, and refuses a write the page would refuse or draw as a strip (rule `page-item-design`, decision `page-item-design`). Republish the design first: the check reads the page you last published. On a moved repo, the check reads a copy of the skill's `page.html` with the item's designs spliced in (the picture check of `store_write.py`), so no republish comes first.

1. Draw each option on the first device of the repo's app kind: the Duo folded for an iOS app, a
   phone width for a web app. Draw it at the width of the first device that
   `python3 ~/.claude/lint/layout.py devices <repo root>` prints. Where it prints `unknown` or no
   size, draw at the page's default width (`FIT_W` in `page.html`; read it once with
   `grep -n 'const FIT_W' <skill folder>/page.html`) and leave `drawn` unset. Set `drawn` whenever
   you draw at another width. The page scales it to the card. A picture taller
   than the card's 480px box scrolls inside the box. The full mockup stays one tap away ("Open full size").
2. Put a "Sample" banner at the top of each mockup: it says that no figure on it is real. Give the
   banner the attribute `data-sample`: the question's card then shows a "samples/mockup" badge. Label
   what exists with a dashed "Today: <part>" and what the option adds with a dashed "New: <part>".
   Put the whole mockup in one HTML string. Write `<` as `\u003c`.
3. Build the new page as "Keep the page on main's code" steps 1 and 2 say, from the saved live page:
   `<out>` keeps the live roadmap block with the live designs. In `<out>`, add `"slug": "<html string>"` to the JSON in
   `<script type="application/json" id="designData">`, and change nothing else. Never edit the live
   page's own code.
4. Add `designs: [{slug, label, file, commit}]` to the item, one per option, and set `design: "<slug>"` on each option.
   - `commit` is the full 40-hex id of a pushed commit that holds `file`. The page then shows the mockup as it was
     when you asked.
   - A store write (`store_write.py`) that sets an item's `designs` or `options` refuses an entry whose `commit`
     origin does not hold with that `file` in it (`design-commit`). It runs the picture check on the mockup at that
     commit, not on the published page (`page-item-design`). With no Chromium it writes and prints a note.
   - Every design carries `file`, the path of its mockup file, in the repo's design folder (`docs/design/<item folder>/<file>`). Write the mockup there
     first, then commit and push it: git is its home. A machine-home path (`~/Developer/<repo name>-imports`), a path in a Claude app folder,
     such as `side-session-notes`, or a link is refused: an account switch loses it (guard rule `mockup-home`, decision `mockup-home`).
   - A design may carry `focus`, a selector of an element inside the mockup. The option card then
     shows that element, scaled to fit the card, so the part being decided is in frame.
     Without `focus` the card shows the whole mockup. Either way the picture is scaled to fit the card (a wide one on a phone: see `drawn`), at most 480px high and never narrower than 120px. A picture more than 1px over that height stays 480px high and scrolls in its box, and opens at the top of what the card shows. It draws as wide as a 390 × 844 phone picture (221.8px), or as the card's column less its border and scrollbar if that is less. A wide picture that slides (see `drawn`) keeps reading size instead. A picture 1px over draws 480px high, and up to 3px of its bottom edge is hidden. Set `focus` on each design to the element
     being decided, such as the late-package row with its buttons.
   - A design may carry `size` (`{w, h}`, the size in mockup pixels of what the card shows: the
     focused element, else the whole mockup). The card reserves that height before the mockup loads,
     so the first paint does not jump.
   - A design may carry `drawn` (a number, the width in mockup pixels it is laid out at; default `FIT_W` in `page.html`).
     The page draws the mockup that wide and scales it to the width it has. Set it on any design wider
     than a phone. On a phone, the width of such a picture alone can take it under reading size. Then its card
     and its full-screen view keep reading size and slide sideways, with a fade at the right edge until slid
     to the end. In the view, "Whole screen" fits it, and the same button goes back ("Reading size", or
     "Back to the part" for a design with a `focus`). The
     card's 480px height limit can still scale a tall part under reading size. On a wider screen it shows
     whole. One kind of card does not keep reading size or slide. It is a two-screen shot that says to open it (see `device`). Its card draws the shot
     whole, fitted.
   - A design may carry `device`, the name of the device it is drawn on. A two-screen device (an open
     Duo) has its fold at half of `drawn`. Write "Duo" before "open" or "unfolded": "Duo, open" matches, "Open Duo" does not. On a phone card, a part that fits one half shows as usual.
     Else the card draws the whole shot and says "Open to read across the fold". Its full-screen view
     slides as `drawn` says.
   - A design may carry `option` (an option's `key`) and `width` (a name such as `Wide`). Each extra
     width of an option is one more design with that `option`. The first design of an option is its
     picture on the card.
   - A design may carry `state`, a slug such as `late-package`: the state of the mockup this picture shows. The mockup side of the contract: the mockup reads `#s=<state>` from its URL hash on load and on `hashchange`, and draws each state as an element with `data-state="<state>"`. The page opens the picture at that state, in the card frame and the viewer, and adds the state to the viewer title. The viewer's "Open this state" opens the mockup at that state in a new tab. The button on a front preview opens the viewer at that design. A `state` that no `data-state` element in its mockup carries blocks the item, with a line that names the option. Two options may share one mockup and differ by `state`: give each such design its `option` key.
   - The viewer lists every option's designs at every width, in option order. Its label reads
     "<option title> (<width name>)", with "N of M", Prev, Next and "Open full size". Prev and Next
     wrap at the ends. A width with no name reads `Phone`. A design with a `focus` opens on that part,
     with a "Whole screen" button. On a screen 961px wide or more, two or more options offer "Wipe":
     one picture of this option and the next, with a line to drag, or to move with the arrow keys.
5. Run the `--check` of "Keep the page on main's code", step 4, on the built page. Then republish it to the same URL with the same capabilities. Whether the database stays
   is unmeasured until the step 4 live check of "Update a repo's pages".
   A republish replaces the whole page, so run this step in one session at a time. A second session
   that read the page earlier would overwrite the first one's mockups. A lane never does this step:
   triage does (see "Add an item").
   On a moved repo, skip step 5. Push the design file to origin before the write: `store_write.py` checks the design's `commit` on origin (`design-commit`).

The mockup leaves the page when its question closes and the page is next republished. The page
holds 16 MB, so about 300 mockups of 50 KB fit. A frame cannot show another artifact.
