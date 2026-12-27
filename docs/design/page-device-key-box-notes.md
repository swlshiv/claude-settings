# Waiting page: one key form at the top of the list (design notes)

Mockup: `docs/design/page-device-key-box.html`. Designer kind: informed (the brief named none). It runs
`skills/waiting-page/page.html` at origin/main 826b5577a2 as the hosted page, with a server in memory. No real key is in the file.
The placement is settled (session pick after a refuter run, item 1263). It replaces the bar panel in `page-device-key-notes.md`.

Deep links: `#s=first|safari|checking|refused|unreached|saved|atload|send|poll|receipt|status|form|formreceipt|formrefused|formsaved`,
`&w=phone|short|desktop`, `&t=light|dark`, `&lab=off`. Focus id: `#box-above`, the first frame.
Sizes: 390x844, 844x390 and 1100x760, light and dark. `layout.py devices` prints `unknown` for this repo. The two phone sizes come from
the brief, and the desktop size from the earlier mockup.

1. **Where the form stands.** Between the tabs and `#qView`, outside the list.
   - Gain: no render of the list touches a half-pasted key, and the Status tab opens the same form. Loss: none seen.
2. **Only content until the list has loaded once.** The tabs, list, Ask area and bar hide. A stored key that is refused at load does the same.
   - Gain: one thing to do, and nothing on screen moves. Loss: no Status tab without a key. Its read needs the key too.
3. **In a Safari tab on the phone, the Home Screen steps come first.** The field stays below them, with an outlined Save key.
   `navigator.standalone === false` tells such a tab.
   - Gain: he does not paste a key that the home-screen app cannot see. Loss: more words on that one screen.
   - Unchecked: that the home-screen app keeps its own storage.
4. **After a refusal, the bar changes and nothing else moves.** Copy answers stays, as today after a refused Send. Every other Send is off
   and says "Paste a new key first."
   - Added words, for two cases that "nothing sent" would tell falsely: "Key refused, the rest not sent" when a Send stops part way,
     and "Key refused, still sent" when an Undo is refused. Neither is drawn as a state.
5. **Close and a saved key go back to the place he left.** The bar then says "Key saved." before its usual words.
   - Gain: he presses Send again with no scrolling. Loss: he does not see the top of the list.
6. **While the form is open, Paste new key is an outline**, so Save key is the one filled button. On a screen 500px high or less, the Ask
   button hides while the form is open, because it would stand on the form's corner.
7. **Only a 401 counts as refused.** Any other answer, or none, says "Could not reach the page". Only a refused key marks the field.
   A key with a space or a character that a header cannot carry is refused with no request.

The result of Save key shows below the field, a departure from the drawing after the screen review of Dec 24, 2026.

## What the builder needs

- One helper for every request that carries the key. Each place in `page.html` that reads `waiting.key` needs the same 401 answer.
- A 401 to an older key says nothing about the key now stored. A later 200 or 304 clears the refusal by itself.
- After a save, read `/state` again at once, and read `/status` again if that tab is open. The mockup sends a `focus` event for this.
- A check has no Stop control. It ends when the browser gives up on the request.

## Open

- With an earlier receipt in view, "1 answer sent." stands above "Key refused, nothing sent". Both are true, of two Sends, but they
  can read as a contradiction. Naming the items would fix it: "Key refused, No. 43 not sent".
- Not run on a phone: this form with the iOS keyboard up. The phone frames compare the field with the keyboard top measured earlier, y 590.
