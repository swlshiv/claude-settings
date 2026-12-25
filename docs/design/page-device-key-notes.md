# Waiting page: the device key and the sent words (design notes)

The key's placement is settled: one form at the top of the list (item 1263). `page-device-key-box-notes.md` holds that design, and it
replaces items 1 to 9 here, the key panel in the bar included. The sent words (item 10) stand.

Mockup: `docs/design/page-device-key.html`. Designer kind: informed (the brief named none).
Screen: `skills/waiting-page/page.html` at origin/main a5a6cb8f9a2. The mockup holds that page whole, as a JSON string,
without its Google Fonts links. Each frame runs the page itself with a store and a Worker in memory, and makes the
state with the presses a person makes. The mockup's `#newcss` and `#newjs` hold the new parts. The checks under each
frame measure that frame. No real key is in the file: any words save, `wrong` is refused, `offline` gets no answer.
Host: decision `page-moves-off-claude-artifacts`; `skills/waiting-page/host/core.mjs` and its README.

Deep links: `#s=first|nokey|refused|pasted|unreached|saved|forget|sent`, `&v=bar|box|both` (on `sent`:
`&v=today|new|both`), `&t=light|dark|both`, `&w=phone|desktop|short|small`, `&lab=off`, `&hide=bar,box`.
Focus ids: `#bar-panel`, `#box-above`, `#words-today`, `#words-new`.
Sizes: phone 390x844 with a home-screen app's 47px and 34px safe areas, desktop 1100x760, phone on its side 844x390,
small phone 375x667. `layout.py devices` prints `unknown` for this repo, so these come from the brief and earlier
mockups. Themes: light and dark.

What binds: every route of the Worker gives 401 without a good key, so the key loads the questions and also sends the
answers. The bottom bar takes at most 40% of the screen (the page's own rule, `.bar`).

## The choice: where the key is asked for

1. **Key panel in the bar** (`#bar-panel`). It opens inside the bottom bar, above the Send row.
   - Gain: it answers where Send was pressed, and the page does not move. The field is in thumb reach. The named picks
     sit under the field and stay above the iOS keyboard in portrait. It fits the 40% rule at every size drawn.
   - Loss: while open, it covers about a third of a phone screen. Send receipts and
     the ask receipt hide until it closes, on every size. Their Undo needs the key too.
   - Departs from: decision `page-ask-sheet-bar`, owner, 2026-12-19 13:56 CST. On a screen 500px high or less, the ask
     receipt's first line stays whole and the newest send receipt still shows. With the panel open, neither shows.
     There is no room for the panel, a receipt and the Send row in the bar at that height.
   - Owner grant: yes.
   - Pick: yes.
2. **Key box above the list** (`#box-above`). It is a card at the top of Questions.
   - Gain: the bar stays small. The words have more room.
   - Loss: a refused Send jumps the page to its top, away from the question. The box pushes the list down. With the
     iOS keyboard up, the bar with the named picks is hidden.
   - Pick: no.

## The iOS keyboard

Measured on the iPhone 18 Pro simulator, iOS 27.2, with real taps. The keyboard's top is at y 590 in portrait.

| Where | Key panel in the bar | Key box above the list |
|---|---|---|
| Home-screen app, portrait | PASS: field ends at y 387; refusal, Save key and picks in view | not run |
| Safari tab, portrait | PASS: field, Save key and refusal in view (field ends at y 389); Safari's address pill covers the end of the picks line | field PASS (ends at y 292); named picks hidden |
| Full-screen web view, on its side | field and Save key in view; the "Device key" label was clipped beside a refusal; the keyboard's toolbar covers part of the picks line | not run |
| Safari tab, on its side | FAIL: only a strip of the field shows | not run |

- The clipped label is fixed in this file: on its side, the label stays for a screen reader only while a refusal shows.
  The fix is measured in `shoot`, not on the simulator again.
- Safari on its side leaves almost no page between its bars and the keyboard, so the box is likely no better there. It was not run, so
  this case favours neither placement.
- Unchecked: a real phone, and any other iPhone size with its keyboard up.

## The parts both placements share

3. **One form.** "Device key" label, a password field and Save key beside it. Gain: iOS keeps both above the keyboard,
   and 16px text stops its zoom. Loss: the field is about 240px wide on a phone, so the key's end is not in view.
4. **Words.** First: "Add this device's key. It loads your questions and sends your answers. You paste it once on each
   device." Refused at Send: "The server refused this device's key, so nothing was sent. 2 picks are still here."
   Refused at Save key: "The server refused that key. Check it, then paste it again." No answer: "The server did not
   answer, so the key is not checked yet." Only a 401 counts as refused. The colour is the page's due colour, not the
   Blocking red.
5. **Picks stay visible in every state.** The bar names them: "2 ready: No. 41 A, No. 43 B." It names three at most,
   then "and N more". After a reload with no key the list cannot load, so a "2 picks kept on this device" card shows
   each number, title and picked option.
   - Cost: `waiting.draft` must also store each picked item's number, title and option words.
   - Dropped: keep the whole last list on the device. It would leave a private repo's questions there after Forget key.
6. **No key and the form closed.** Send becomes "Add key", and Copy answers shows, as it does today with no store.
   Every other Send is off with the reason "Add this device's key first."
7. **Key saved.** The panel gives way to "Key saved on this device." Later, one line at the foot of Questions says
   "This device has a key." with Forget key.
8. **Forget key** acts at once, with "Key forgotten on this device." and Undo for 8 seconds, as Undo send has. The
   picks stay. Dropped: ask first, which the old mockup had. It adds a press to an act that Undo reverses.
9. **Short screens** (500px high or less): the title and the plain line hide in the panel. The refusal stays.

## The sent words

10. Today, on the Worker: "2 answers sent. No session was told. triage reads its answer at its next wake or turn
    start." That is false there, because the mail itself wakes the session. New: "2 answers sent. A wake was sent."
    These are the page's own words (`TOLD`).
    - Gain: true, and shorter. Loss: none seen. Pick: new.
    - "No session was told" stays true, and stays, where the page still runs as an artifact with no wake.
    - Change every use: `ANSWER_NOT_TOLD` in `sendAll` and `addToQuestion`, `NOT_TOLD` in the ask send, the
      "Telling Claude" line in between, `notifyClaude` and `canTell` (also used by `undoSend`), and the two places that
      act on `=== TOLD`. A 200 from `/send` means the mail is written, and that is the wake.

## What the builder also needs

- The page has no viewport tag. Add one with `viewport-fit=cover`, and pad the page's top by the safe area.
- The Status tab needs the key too: `GET /status` gives 401 without it.
- No repo name is known before a key, so the header says "Questions".
- The Worker's content policy must allow the page's Google Fonts, or the page falls back to system fonts.

11. **Paste the key after Add to Home Screen**, in the home-screen app.
    - Gain: the app has its key at first open. Loss: none seen.
    - Why: the home-screen app is believed to keep its own storage, apart from Safari's (unchecked). A key pasted in
      Safari first would then have to be pasted again, and "once on each device" would be false.
    - Departs from: decision `page-moves-off-claude-artifacts`, his hand act 7: "open the URL, paste the key, Add to
      Home Screen".
    - Owner grant: yes. Pick: after.

## Open

- Should iOS Passwords offer to keep a copy of the key? Drawn: no. A copy survives cleared storage, but it is one more
  place that holds the key.
- The panel does not say where to get a key, because the plan does not fix that step's words.

Owner grant: yes on item 1 (with the choice between items 1 and 2) and on item 11.
