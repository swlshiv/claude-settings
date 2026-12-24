# The settled design for round 3 (task, plan and refuter report sit beside this file: designs-round3-{task,plan,refuter}.md)

Where this file and the plan differ, this file wins.

## Reads (page.html, hosted only)

1. `designKey(d)` is `file@commit`. Mockups are held under it, so an old and a new drawing never mix. An entry with no `file` or no `commit` shows "This design is missing from the page." at once. It is never read, never awaited, and never keyed `undefined@undefined`.
2. `holdDesigns(items)` replaces `readMocks`, `nextMocks`, `readMock` and `drawMocks`. It reads each design not held, four at a time, and shares a read in flight. It awaits first tries only.
3. In `read` inside `hostDb`: first the shape checks (today 5768-5769), then `await holdDesigns(...)`, then the `n < applied` test, then the hand-over. So a good `/state` read is drawn only with its pictures. A malformed view still fails inside the `try`.
4. The items it waits for come from the incoming view and its answers, by the same filter as `settleItems` (1975), never from `state`. Closed items never hold the first draw.
5. A first try stops at 5 s and a retry at `HOST_POLL_MS` (`setTimeout` with an `AbortController`). Any answer that is not 200, a 404 included, is a failure to retry on the next good poll, a 304 included. Until then the frame says "This design was not read". A late success calls `render()`.
6. A Send never waits for a mockup.

## Redraws

7. `file@commit` and its held state go into `signature`, the options' `data-d`, a new `data-d` on `.dprev` with a `same` test in `patch`, and the `stageFrame` key. `signature` stops dropping `file` and `commit` on the hosted page. A commit-only change redraws the picture. The claude.ai page's signature does not change.
8. `isSample` does not cache a mockup that is not held.
9. `fitFrame` starts from the size held for this commit, else the last size for that file.
10. Delete: `keepStill`, `readLine`, `samePlace`, `markSample`, `MOCK_NOTE`, `MOCK_AT`, `f.fill`, and any min-height pin. The resize handler is a plain refit again. Keep `withNonce`, `LINK_SCRIPT` and the caret lines in `patch`.

## Full size (`GET /frame`, core.mjs)

11. Keep the route, the message handshake, the own-origin check on the message, and the clearing of `opener` before anything else.
12. The policy drops `sandbox allow-scripts` and allows only what this needs: the page's own inline script, `frame-src data:`, and what the mockup inherits. `connect-src 'none'`.
13. The mockup goes into `<iframe sandbox="allow-scripts allow-same-origin" src="data:text/html;charset=utf-8;base64,...">`, encoded as UTF-8. A `data:` document has an opaque origin, and its inner srcdoc frames share it, so their buttons and sizes work.
14. Never a srcdoc or `blob:` frame there: with `allow-same-origin` either one gets the origin that holds the device key. A test goes red on that swap.

## Known limits, for the pull request record

- 7 of 60 mockups test `self !== top` and draw their single-page layout at full size.
- 5 mockups load their own URL in an inner frame and stay blank, on claude.ai too.
- After a failed read, its picture arrives late and can move lines.
- The first draw on a new device still grows from about 200 px, as on claude.ai.
- Inline `onclick=` handlers do not run in card frames. Safari is untested.

## Cases to write first, red on the branch head

- With design reads held, the page shows Loading and no card. On release the card's first draw has its pictures and its badge.
- A read held past 5 s: the card draws with "not read"; a later poll fills it.
- A new commit: the old picture stays until the new one is read. A commit-only change on an option card, and on a loose preview, shows the new one.
- Commit and `state` (or `focus`) change together: no false warning; focus, caret and typed text survive.
- A 404, then found: filled at the next poll.
- A redraw starts at the last size.
- A malformed view fails the read as before, with no throw outside it.
- A closed item's held mockup does not hold the first draw.
- An entry with no `file` or `commit`: "missing", no request, no wait.
- `/frame`: an inner srcdoc frame's `contentDocument` is reachable from the mockup and a button that changes it works; from the mockup, `localStorage`, `fetch('/state')`, `top.opener`, `parent.document` and `window.open` give nothing; a mutant that swaps the `data:` frame for srcdoc or `blob:` goes red; a message from another origin is ignored.
- Green controls: a Send during the wait posts at once; the claude.ai cases do not change.

Cases that go: the "keep … within 1 px" set and arrival with the Designs tab open (the behaviour is removed), and "missing, and is not asked again" (reversed). Re-point: reading note, card arrival, hung read, lagging view, caret.
