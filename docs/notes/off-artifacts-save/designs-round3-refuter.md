**HOLDS WITH CHANGES** (`revise`). A and B hold in outline. Act 6 and C should change. I read 96fe084151; lines are `skills/waiting-page/page.html`.

**Extra part:** the brief's "Prior work" line. I did not use it.

**Premises broken**

1. **"Full size needs a second origin or Worker; else `contentDocument` stays null": false.** A `data:` frame has an opaque origin, and its nested srcdoc frames share it. I probed 60 `docs/design` files in headless Chromium at 390 and 1280:
   - 53 match a top-level load on frame count, frame heights, page height and text length. No inner `contentDocument` was null.
   - The other 7 test `self !== top` and draw their single-page layout (e.g. `ask-dismiss.html:1169`).
   - Own and parent `localStorage`, parent document and `fetch` all threw. `top.opener` and `window.open` gave null.
   - Not checked: button clicks, Safari, a phone.

2. **Act 3, "held or not" shows a new commit: false.** `signature` strips `file` and `commit` (3115-3116), and `data-d` omits the commit (2994). Going from one held commit to the next changes neither, so the card never redraws.

3. **Act 6 is a safe step back: weak.** It writes raw mockup HTML into a `blob:` page on the key's origin. Only the inherited policy then protects the key, and Safari is untested. The record forbids this: that page "holds only" a sandboxed frame (865958665b, line 35). It also removes a working window and adds a switch blocker that needs a deploy grant.

**Simpler route for C (one Worker, no new deploy target, no setting)**

Keep `/frame` and its message handshake.
- Drop `sandbox allow-scripts` from its policy and add `frame-src data:`.
- Replace `document.write` with `<iframe sandbox="allow-scripts allow-same-origin" src="data:text/html;charset=utf-8;base64,...">`. Encode as UTF-8.
- Keep clearing `opener` first: a cross-origin child can read `top.opener`.
- Never use srcdoc or `blob:` there. With `allow-same-origin`, either one gets the key's origin. Add a test that goes red on it.

It gives up the side-by-side layout of those 7 files. Item 1263's two mockups hold no script or iframe, so they are unaffected.

**Changes required**

1. Replace act 6 and section C with the route above. Drop "C blocks the switch", and correct the record's full-size text.
2. In act 3, put `file@commit` plus its held state in `signature`, `data-d` and `.dprev`. Stop stripping them.
3. In `read`, run the shape checks (5768-5769) before `holdDesigns`. At 5767 the view is unchecked and outside the `try`, so a malformed one throws.
4. `holdDesigns` must pick open items from the incoming view and its answers, by `settleItems`' filter (1975). On first load `state` is empty, so closed items could hold the first draw.
5. An entry with no `file` or `commit` must show "missing", never the key `undefined@undefined`, and must not be awaited.
6. Add cases for changes 3, 4 and 5, and for a commit-only change on an option card.

**Unknown:** the Worker's view lag, and real `/design` read times against the 5 s limit.