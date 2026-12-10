# Waiting page rail strip polish: design notes (informed designer 1)

Mockup: `docs/design/page-strip-polish-informed-1.html`. Screen: `skills/waiting-page/page.html` at main d5d16bf8df:
the rail CSS (lines 72 to 109), the turn mark CSS (lines 892 to 906), `TURN` and `turnShape` (line 2212), and `renderRail` (line 2945).
Deep links: `#s=open|wait|mate|repos`, `&v=new|today`, `&t=auto|light|dark|both`, `&w=all|390|700|1020`, `&p=auto|coarse|fine`,
`&hide=quiet` (or `&o=disc`), `&lab=off`, `&check=1`, `&focus=<id>`.
States: `open` is the owner's screenshot (27 open, 2 of 29 sent). `wait` puts 1093 and 1079 in "Waiting on triage" (4 of 29 sent).
`mate` has 1030 waiting on triage while its group mates are open, so it stays in Whenever (3 of 29 sent).
`repos` splits Whenever into two repo runs. The second repo, "home", is a placeholder.
Sizes: 390 (phone, touch, 44 px chips), 700 (one column, mouse), 1020 (side rail, mouse). Light and dark.
`layout.py devices` prints `unknown` for this repo, so these are the brief's sizes.
The frames read their own width, not the window. In page.html the 961 px media query stays as it is.
The harness class `sim-coarse` stands for `(pointer: coarse)` in the 390 frame. It is not for the builder.
Tokens: page.html's own, with the `--r-*` values that page.html's `derive()` gives for brand `#b45f06`.
Fonts fall back offline, so the titles are cut with the fallback face.
Titles past the twelve in the owner's screenshot are placeholders.
`&check=1` prints a verdict on each frame. It checks that the chips on a row share one centre (1 px), that a column's numbers share one
left edge, that no number is cut, and that no chip or frame leaves the rail.
New: PASS on every state, width and theme, with and without the option.
Today (`&v=today`): FAIL, 5 px off the centre line at 390 and 700, and 5 px off the left edge at 1020.
The CSS the builder needs is in `<style id="newcss">`. Its `.v-new` scope is for the harness only.

## 1. One centre line for each chip row

- What: `.chips-n { align-items: center; }`. A chip in a dashed group frame now shares its row's centre line.
  Today `.chips-n` (line 87) sets no `align-items`, so a framed chip sits 5.5 px lower: 4 px padding plus a 1.5 px border.
  The frame keeps its padding and border.
  A repo run (`.rrun`, line 1135) is its own flex row inside `.chips-n`, so it gets the same rule and the same gaps: `.rrun { align-items: center; gap: 12px 8px; }`.
  In the side rail it stays a column with a 4 px gap.
- Gain: every chip on a row lines up, on touch (44 px) and with a mouse (32 px).
- Loss: a row with a frame stands 11 px taller than a row without one.
- Pick: this one (owner agreed, 15:38 to 15:40 CST Dec 10).

## 2. More room

- What:
  - Chips are 56 px wide (line 88, today 48).
  - The gap between chips is 8 px, both outside and inside a frame. Today it is 6 px outside (line 87) and 4 px inside (line 94).
  - Rows wrap 12 px apart.
  - At 960 px and narrower, the rail keeps 16 px padding and a 16 px gap (line 109, today 12 px and 10 px). Each tier gets a 12 px top padding and a 12 px gap (today 8 px).
  - The `○` before an Answered number gets a 4 px gap.
- Gain: the strip reads as separate targets, and a number with a disc still fits in its chip.
- Loss: at 390 a row holds 5 chips, not 6, so the phone rail grows by about one chip row per long tier. The height in pixels is unmeasured.
- Pick: this one (owner agreed).

## 3. Side rail: framed numbers on the same left edge

- What: at 961 px and wider, the frame takes `margin-inline: -5.5px`. It sits in the rail's 16 px padding, so 1091 starts on the same edge as 1075.
  Today a framed number sits 5.5 px to the right (line 94 with the column block at line 99).
  The negative margin offsets one box on purpose, which `ux-gap-on-parent` allows.
- Gain: the side list reads as one column of numbers.
- Loss: the dashed frame comes within 10.5 px of the rail's edge.
- Pick: this one. It is the side-list form of item 1.

## 4. No pen. A disc on each Triage's-turn chip, wherever it sits.

- What: `renderRail` stops drawing `turnShape("you")` on a chip. A chip with no mark is your turn.
  A chip that is Triage's turn keeps the disc (`glyph("wait")`), in "Waiting on triage" or in a tier.
  It sits in a tier in two cases: a group mate is still open (decision `answered-returns-waiting`, the group rule), or the owner is changing the answer.
  Each chip's `aria-label` keeps its turn words ("Your turn" or "Triage's turn").
- Gain: the dense strip loses 27 pens. The one mark left is rare, so it stands out.
- Loss: "no mark means your turn" is learned, not stated. The list's cards still carry the "Your turn" pill.
- Pick: this one (owner agreed; coordinator correction, Dec 10).
- Owner grant: yes. Decision `answered-returns-waiting` says each tier card is marked "Your turn" and the left list's legend names both shapes. The record needs that sentence rewritten for the rail.

## 5. Legend: one entry, only while a disc shows

- What: the legend holds one entry, the disc and "Triage's turn". It shows only while a chip on the rail carries a disc.
  Departs from: `renderRail` line 2983, which names both shapes whenever any chip has a turn mark. Not blocking.
- Gain: in the common state (`#s=open`) the legend is gone. That is one line less, with nothing on the rail for it to explain.
- Loss: the disc's meaning shows only while a disc is on screen. That is also the only time it is needed.
- Pick: this one. Owner grant: yes (the same record as item 4).

## 6. Option "Quiet chip": the answer to "a better way than an icon"

- What: a Triage's-turn chip also takes the `--chip` fill, no edge and `--muted` ink. Hover still draws the accent edge.
  The disc stays, so the turn is shown by shape, not by colour alone. "Hide Quiet chip" (`&hide=quiet`) shows the disc alone.
- Gain: the chip reads as "not in your hands" before the eye finds the 10 px disc. It reads the same way inside a group frame (`#s=mate`).
  Contrast, measured: muted ink on the chip fill is 5.71:1 in light and 6.37:1 in dark. The accent disc on that fill is 4.95:1 in both.
- Loss: a quiet chip can look disabled, but it still opens the thread. A ready-to-send chip keeps its accent fill and is not quiet.
- Pick: Quiet chip. The owner culls.
- Focus for this choice: Quiet chip `#s=wait&focus=c-1079`. Disc only `#s=wait&hide=quiet&focus=c-1079`.

## 7. "Waiting on triage" when empty: no change

- What: the group prints nothing when it has no item, as today (`if (by.wait.length)`, line 2981). No empty line is drawn.
- Pick: keep today's behaviour (coordinator correction, Dec 10).

## 8. Ask row: no change, and one icon now has two meanings

- What: the "Ask 0" row (`askRailRow`, line 3349) keeps its half disc, and it lines up with the other row heads (checked).
- Open question: the legend now says the disc means "Triage's turn", and the Ask row shows the same shape. Rule `ux-one-plain-name` says each icon has one meaning.
- Options:
  - (a) Keep both. Both mean "with someone else".
  - (b) Give the Ask row its own glyph.
- Pick: (a) for this lane. The coordinator said to leave the row as it is.

## 9. For the builder

- Test, 390 and 700 (touch and mouse): each chip's vertical centre on a row equals its row neighbours' centres within 1 px. Include a group in the row, both directly in `.chips-n` and inside a repo run.
- Test, 1020: each `.nchip .no` left edge is equal within 1 px, framed or not.
- Test: no pen SVG in `#rail`.
- Test: `.tlegend` is absent when no chip is Triage's turn. It holds one entry when one is.
- Test: each chip's `aria-label` still names its turn.
- The `&check=1` code in the mockup shows the measurement.
