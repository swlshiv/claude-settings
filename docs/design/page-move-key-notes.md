# Page move, slice 1: the device key on the phone

Mockup: `docs/design/page-move-key.html`. Screen: `skills/waiting-page/page.html` at 79d4413a. Its CSS (lines 10–407) is copied whole. Only `#newcss` is new.
Plan: decision `page-moves-off-claude-artifacts` (the page moves off Claude artifacts), slice 1 and round 3 ("the phone holds a device key, pasted by hand").
Deep links: `#s=today|first|first-box|checking|refused|missing|safari|saved|forget-undo|forget-ask`, `&t=both|light|dark`, `&lab=off`, `&hide=first,first-box,forget-undo,forget-ask`.
Size: iPhone 390 by 844, as a home-screen app, light and dark. `layout.py devices` prints `unknown`, so the width comes from the brief and the 390 band of earlier page mockups. The status bar (47px) and the home indicator (34px) are drawn, because the frame's safe-area insets are 0.
Designer kind: informed.

## What differs from today's page

- New: a key panel, a no-key line, a Home Screen line and a Forget key line. Today's page has no key: `window.claude.use("db")` gives the store.
- New: the body pads the top safe area. In the Claude app the frame did this. As a home-screen app the page draws under the status bar.
- Kept as today: the repo bar, tabs, overview, tiers, item cards, options, Ready line, None of these, note, the bar and its Send. Placement, parked lines and filters belong to the lucidity lane and are drawn as today.

## 1. Where the key goes on first open (pick: key panel in the bar), focus `#keyPanel` / `#keyBox`

- Key panel in the bar (`first`). A panel sits in `.bar` above the status row, in the same place and with the same shape as the Sent panel (`renderSent`, `.sent`).
  - Gain: the field and Save key are in thumb reach (ux-thumb-zone). It opens where Send is pressed when a key is missing or refused (ux-answer-at-press). It adds one more panel to an existing slot, not a new place.
  - Loss: it covers about a third of the screen until Save key or Not now.
  - Unmeasured: how iOS places a fixed bar when the keyboard opens for the field. Check it on the phone before build. If the field hides, use the box.
- Box above the list (`first-box`). A card-shaped box above the overview.
  - Gain: it is in the page flow, so the keyboard cannot hide it.
  - Loss: it is at the top of the screen, out of thumb reach, and far from the Send it turns on.
- Hide controls: "Hide key panel in the bar" and "Hide box above the list".

## 2. The words in the panel

- Title: "Add this phone's device key". The line: "The key lets this phone send your answers. Only this page's server reads it. You paste it once on each phone."
- Each claim follows the plan: one key per device, a hash on the Worker, pasted by hand. The line does not name the Worker or GitHub.
- Gain: one plain line on what it is. Loss: it does not say where to get the key. The plan does not say who makes it (Input Needed).

## 3. The field and Save key

- A bound `<label>` ("Device key"), `type="password"`, `autocomplete="off"`, `autocapitalize="off"`, `autocorrect="off"`, `spellcheck="false"`, 16px, so iOS does not zoom on focus.
- Save key checks the key with the server before it stores it (`checking`: "Checking…" in Save key's own box). A refusal shows under the field (`refused`). The code shows inline, as today's "Not saved (code)" does (`sendAll`).
- Gain: a mistyped key is caught at paste, not at the first Send. Loss: one request.
- Owner grant: yes. Should iOS Passwords keep a copy (`autocomplete="current-password"`)? Gain: after iOS clears the page's storage, the phone offers the key again, so recovery does not depend on the storage it recovers. Loss: the key is also in iCloud Keychain, not on this phone only. Drawn: no copy, as the plan reads ("stored on the device").

## 4. No key, and a refused key (calm lines)

- `missing` (after Not now): the status row says "No device key on this phone, so Send is off. Your picks are kept." Add key opens the panel. Send stays visible and off.
- While the panel is open, the status row says "Send turns on once a key is saved." (ux-control-earns-place).
- Picks are kept by today's draft store (`saveDraft`, local storage). Neither line uses the Blocking red. A refusal uses the Upcoming colour on the field's edge and message only.

## 5. Opened in Safari (`safari`)

- When the page is not running from the Home Screen (`navigator.standalone` is false), the panel adds: "Open this page from your Home Screen. In a Safari tab, iOS can clear the key after 7 days."
- Source: the plan, "iOS clears script storage after 7 days without the home-screen install, so slice 1 tells the owner to install it". Gain: the owner learns why the key may vanish. Loss: one more line.

## 6. Key saved, and Forget key (pick: Undo after)

- `saved`: the status row says "Key saved on this phone." once. Later visits show the key nowhere except one quiet line at the foot of Questions: "This phone has a device key." with Forget key (focus `#keyFoot`).
- Undo after (`forget-undo`): Forget acts at once. "Undo forget (8)" counts down, with the same 8 seconds as Undo send (`UNDO_S`). Gain: one press, the same pattern as Send. Loss: a key forgotten by mistake after 8 seconds must be pasted again.
- Ask first (`forget-ask`): "Forget this phone's key?" with Forget key and Keep key. Gain: no surprise. Loss: two presses, and a pattern the page does not use elsewhere.
- Hide controls: "Hide Undo after" and "Hide ask first".

## 7. Forced by the move, for the builder (not drawn)

- Head: `viewport-fit=cover`, home-screen capable, status bar style `black-translucent` (so `body::before` in `--hdr` shows behind it), `theme-color` per scheme from `--hdr`, an apple-touch-icon. The `claude:viewport-fit-sides` meta retires.
- `body { padding-top: env(safe-area-inset-top) }`.
- Fonts: the page loads Atkinson Hyperlegible Next and IBM Plex Mono from Google Fonts. The content-security policy the plan names must allow them, or the page falls back to the system font.

## 8. Not drawn here, and why

- The Status tab, the Ask box and its replies, Designs, comments. Slice 1 is send-only. The plan reads items and Status in slice 2, and has not yet placed the Ask box.
- The send states are in `page-move-send.html`.
