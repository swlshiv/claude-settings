# Waiting page: the old page after the move (design notes)

Mockup: `docs/design/old-page-moved.html`. Designer kind: informed (the brief named none). It runs `skills/waiting-page/page.html` at
71056e754d as the claude.ai page, with a store in memory whose page mark holds `hosted: true`. Its `newjs` block lists each edit to `page.html`.

Deep links: `#s=list|card|unsent|ask`, `&w=phone|tablet|desktop`, `&t=light|dark`, `&lab=off`. Focus id: `#moved-page`, the first frame.
Sizes: 390x844, 768x1024 and 1100x760, light and dark. The widths come from the brief. The phone and desktop heights come from
`page-repo-list.html`. No file gives the tablet's height, so 1024 is this mockup's pick.

The words: "This page has moved. You can only read it." The link: "Open the new page", with its address under it.

## Choices

1. **The line and the link stand in the send bar, where Send stood.** `renderBar` already puts "This repo takes no answers here yet." there.
   - Gain: he sees them on every card and on the Status tab, in reach of the thumb. Loss: the bar covers 150px of the phone's 844px.
   - Not picked: a box at the top. It scrolls away, so an open card would have no way on.
2. **One link, 56px high or more, and as wide as the bar up to 640px.** Its address shows, so he can type it if the link does not open.
   - Loss: at 320px wide the address breaks over three lines.
3. **Everything that sends goes by the page's own list** (`SENDS`, `SENDS_STATIC`). No new list. The unsent words use `heldWords`, unchanged.
4. **An option takes no press and no letter key, and an unpressed None of these is gone.** The options keep their full colours.
   - Gain: no pick is made on a page that sends nothing. Loss: one rule more than the no-sends state has.

## What it departs from

- Departs from: `page-repo-list-notes.md`, choice 7, where he can still pick on a repo that takes no sends. That pick can be sent once the repo is
  hosted. Here it never can, so the page is read only. This holds for a moved page only.
- The bar's words differ from "This repo takes no answers here yet.", which stays for a repo that is not hosted.

## What the builder needs

- **The new page reads the same mark.** So the test is "marked, and no `#hostConfig`" (`moved` in the mockup). The mark alone would freeze the new page too.
- **A failed read of the mark leaves Send on.** The page then does not know that it moved, and an answer sent there goes to the old store. The mockup does not
  solve this. Something other than the page must catch it.
- **The link names no repo.** The new page then opens the last repo used on that device, else the first address in `ALLOWED_ADDRS` (`firstAddr` in `core.mjs`).
  The committed `wrangler.toml` is for the deploy of the page switch, and names this repo there. The live program keeps the test settings, with the test repo first, until he runs that deploy. With `SEND_ONLY_ADDRS` `*`, a repo sends only when its page mark holds `hosted: true`.
  `/?addr=repo/swlshiv-claude-settings` opens this repo each time, whatever the device used last.
  The mockup uses the link as the brief gave it.
- A mark that arrives while the page is open must redraw it. `signature` already holds `noSends()`, and the meta listener calls `render` and `renderAsks`.
- The test for the no-sends state (`noControls` in `page.test.mjs`) checks the bar's old words. The moved page needs its own case, with Ctrl+Enter and a letter key.

## Open, not drawn

- **A pick he made and never sent still looks picked, and no words say that it was not sent.** The no-sends state has this today. He could read it as answered.
  Recommended: the same line, "Not sent:" and the option's name.
- "Your turn" and "1 of 4 sent" still show, though he can answer nothing here. The empty list still says "Sessions add an item here", which is false after the move.
- The Status tab shows the last status that the old page got, with no word that it is old.

## Not checked

- A real iPhone and the Claude app: how it opens a link to another site, and how much of the bottom edge it takes. The phone frame leaves 34px there.
- VoiceOver, axe, forced colours and 200% zoom.
- The page's own fonts. The frames have no network, so they draw a fallback font.
- The page with its real data, its real `claude.use("db")`, and a mark that arrives after the first draw.
