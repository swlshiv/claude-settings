**Plan: do A and B in this change. Take `/frame` out and build C as its own change, which the switch waits on.** I read 96fe084151 and ran nothing.

## Premises
| Premise | Source | Verdict |
|---|---|---|
| The card draws first and its pictures come later | code | Holds: `emitAll()`, then `goodRead()` (page.html:5779-5781) |
| A alone stops all movement | your lean | **Fails in part.** A frame starts at about 200 px and grows once it reports its height. claude.ai runs the same code, but keeps the last size by slug. |
| B: a 404 is final | review F9 | Holds, in `readMock` |
| Inner frames need a shared origin | screen review | Holds |
| A second hostname on this Worker is simple | your lean | **Fails.** The record puts the page on `workers.dev`, which gives one hostname per Worker (platform knowledge, not checked). |

**Simpler route:** hold each mockup under `file@commit`. Old and new drawings then never mix, which removes F8's cause and the copying in `drawMocks`.

## A: findings
- **Hand-over point:** `read` inside `hostDb`, just before `if (n < applied) return;` (5767). Waiting there acts like a slow `/state` reply, which the code already handles.
- **First load today:** one open item (1263) has pictures. That is 2 reads and 83,144 bytes. The Worker also reads the 328 KB view once per mockup.
- **`docs/design`:** 67 files, 4.85 MB. Median 61 KB, largest 532 KB.
- **Cost of a hung read:** first paint, or a new question, waits up to the limit. A Send does not wait: it posts and draws from the state already held.
- **Limit:** 5 s. By arithmetic, the largest file takes 4.3 s at 1 Mbps. Real times are unmeasured.
- **After a failure:** the card draws with "This design was not read". Each good poll retries in the background, a 304 included. The picture then arrives late and can move lines, on this path only.

## Acts
1. **Test-author:** write the cases below, red on 96fe084151.
2. **page.html, reads:**
   - `designKey(d)` returns `file@commit` when hosted, else the slug.
   - `holdDesigns(items)` replaces `readMocks`, `nextMocks`, `readMock` and `drawMocks`. It reads each open design not held and shares reads in flight. It awaits only first tries.
   - Stop a first try at 5 s and a retry at `HOST_POLL_MS`. Use `setTimeout` with an `AbortController`, so the test clock drives it.
   - Any non-200 is a failure to retry. A late success calls `render()`.
   - In `read`, await it before 5767. On a 304, call it without awaiting.
3. **page.html, redraws.** Mark a design "held or not" in four places, hosted only:
   - `signature`
   - the options' `data-d`
   - a new `data-d` on `.dprev`, with a `same` test in `patch`. Today `patch` always keeps the old preview frame, so a new commit would never show.
   - the `stageFrame` key

   `isSample` must not cache a mockup that is not held.
4. **page.html, size:** `fitFrame` uses the size for this commit, else the last size for that file. It uses neither when the mockup is not held. This stops the jump on a redraw.
5. **page.html, delete:** `keepStill`, `readLine`, `samePlace`, `markSample`, `MOCK_NOTE`, `MOCK_AT`, `f.fill`, `FULL`, `fillFull` and the ready listener. The resize handler goes back to a plain refit. Keep `withNonce`, `LINK_SCRIPT` and the caret lines in `patch`.
6. **core.mjs, README:** delete `FRAME_PAGE`, `framePage` and the route. `dFull` goes back to its `blob:` line, using `designKey`. That window inherits the page's policy, so mockup scripts do not run in it (record line 101).
7. **Record and roadmap:** say full size is static until C, and that C blocks the switch.

**Proof:** new cases green, the hosted and served cases green, the claude.ai cases unchanged, and `git diff --numstat` smaller than today's 189 added lines in page.html.

## Cases first (practices P2, P3, P7)
- With design reads held, the page shows Loading and no card. On release, the card's first draw has its pictures and badge.
- A read held past 5 s: the card draws with "not read", and a later poll fills it.
- A new commit: the old picture stays until the new one is read.
- Commit and `state` change together: no warning, and focus, caret and typing survive (F8).
- A 404, then found: it fills at the next poll (F9).
- A redraw starts at the last size.
- Green controls: a Send during the wait posts at once, and a loose preview shows the new commit.

## Cases that go
- **Behaviour removed:** four at a time, the ten "keep … within 1 px" cases, and arrival with the Designs tab open.
- **Reversed by B:** "missing, and is not asked again".
- **Re-pointed:** reading note, card arrival, hung read, lagging view, and caret (drop its same-node check).
- **Moved to C:** the full-size and `/frame` cases, and the two core `/frame` cases.

## C
| | Deploy needs | A mockup's script reaches | Local proof |
|---|---|---|---|
| Second hostname | A domain and zone; same Worker, same secrets | Its own origin, but one routing bug exposes key routes | Two origins |
| **Second Worker (pick)** | A second config and deploy; no secrets | Only an origin that serves one HTML page | Playwright routes two origins, as the served cases do now |
| Rewrite inner frames | Nothing | Nothing new | Cannot work: `contentDocument` stays null without a shared origin |

- The page Worker gets a `FRAME_ORIGIN` setting. Both sides check the exact origin, and the frame page clears `opener` before it writes.
- Prove that the key, `/state` and the opener are unreachable, and that inner buttons work.
- The five mockups that load their own URL stay blank, as on claude.ai.

## Risks
- The first draw on a new device still grows from about 200 px, as on claude.ai. Item 1263 declares no `size`. Tell the reviewer to compare against a fresh claude.ai load.
- A viewer open during a late arrival updates only when reopened or stepped.
- Safari is untested.

## Out of scope
C, any deploy, the `moved` field, other repos, and #5633.

## Input needed
None for A and B. C's deploy needs the owner's grant.