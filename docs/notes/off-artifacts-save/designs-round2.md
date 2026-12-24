# Designs tab, round 2 reports (head 96fe084151)

## built
Done: BUILT. F1-F7, the commit parameter and GET /frame are in, pushed to lane/hosted-designs-tab. Worktree: /home/user/claude-settings/.claude/worktrees/wf_1103b45b-c12-2. Files: skills/waiting-page/page.html, host/core.mjs, host/README.md. No test edited.

Checks:
- Named page cases: 295 pass, 0 skipped. core.test.mjs: 366 pass. message.test.mjs: 32 pass.
- Both safety mutants go red on the head.
- cheap-lints --diff origin/main: 53 of 53 pass.
- New cases now green: the commit and /frame core cases; the /frame window, 1 px line, caret, hung read, shared slug and file, lagging view, "#" link and nonce page cases.

Full size against the file alone, counting frame text, at 1280 and 390: 8 of 60 differ.
- 5 load their own URL with ?frame=1 (brake-pane-bar-top, brake-pane-strip, intercom-pane-a, -b, -controls).
- 3 read their inner frames' document, which the sandbox blocks (c204-scroll, page-sheet-bar-fixes, page-short-screen-fixes).
frame-src would fix neither group.

Choices beyond the brief:
- When a shrink cannot be scrolled away (scroll 0), the pictures that shrank keep their old height.
- /frame also checks that the message comes from its own origin.

Next:
- For the pull request record: scripts in frames that a mockup builds by script are out of scope.
- The decision record's "Mockup scripts" bullet still says full size is a blob: page. That is now stale.
- Cases for a test-author: a failed or lagging read at scroll 0 with a focused box; a /frame opener from another origin.
Doubts: 1. A redraw shorter than the old one can keep blank space under the picture. The new frame reports a height no smaller than the old frame's (read from how scrollHeight works, not measured on claude.ai), and a kept min-height stays until reload.
2. Only Chromium was run. Whether the /frame window keeps its opener on iPhone Safari is unchecked.
3. Inline onclick= handlers still do not run in card and viewer frames under the nonce policy. They do run full size.
4. A /design request with no commit is answered as before.
5. A "#" link now sets the frame's own hash, so it can add a history entry.

## review
Verdict: FAIL
- [Important] skills/waiting-page/page.html:5779-5781 (emitAll, then goodRead, in hostDb); pictureProblem at 2036-2052; signature at 3113-3118 | Item at commit C1 with design state 'one'; focus the note and select 2-5; the next /state read gives commit C2 with state 'two' (the same with focus '#one' to '#two'). | F8 [Important] other (F6 still open): a redraw that changes a design's `state` or `focus` with its commit drops the note box's focus and moves the caret to the end. emitAll draws the new item while DESIGN_HTML still holds the old commit's mockup. pictureProblem then raises a false blocking warning ('names a state its mockup does not draw' or 'shows nothing the focus names'), and the card is rebuilt with the box disabled. drawMocks clears the warning at once, but focus is not restored. Probe: caret [2,5] became [10,10], focus went to body, and the typed Z was lost. With only the commit changed, or with a title change too, focus and caret stayed.
- [Important] skills/waiting-page/host/core.mjs:478,481; skills/waiting-page/page.html:5263 | Worker view without the item at the first read, caught up before the next polls. | F9 [Important] other: when the Worker's view lags and does not yet hold the item or design, the 404 has no `moved`. The page marks the mockup 'missing' and never reads it again. It shows 'This design is missing from the page' until a reload, after the view has caught up. The page only asks for designs that its own /state view holds, so an absent entry means the two views disagree. Probe: 2 reads, then none over two good polls. How often the view lags in production is unmeasured.
- [Nit] docs/design/{brake-pane-bar-top,brake-pane-strip,intercom-pane-a,intercom-pane-b,intercom-pane-controls,arbiter-ruling,c135-multi,page-ask-box,waiting-page,page-sheet-bar-fixes}.html under GET /frame |  | F10 [Nit] other: 10 mockups with inner frames still differ under /frame from a top-level load. Five point an iframe at their own path, which the policy blocks, and frame-src 'self' would not help because the path is then /frame. Four throw on a null contentDocument in an opaque origin, and page-sheet-bar-fixes draws different content. By reading, the old nested blob page has the same sandbox limits. Name this as a limit in the PR record.
- [Nit] skills/waiting-page/host/core.mjs:707 |  | F11 [Nit] Tests: 96fe084151 added the `e.origin !== location.origin` check on /frame with no case. A grep of page.test.mjs and core.test.mjs finds none that opens /frame from another origin.
- [Nit] skills/waiting-page/page.html:5213 |  | F12 [Nit] other: the min-height pinned on a picture after a shrink at scroll 0 is never cleared. A later rotate, resize or shorter mockup can leave a blank gap until the card is rebuilt. Read from the code, not probed.
Probed: FAIL, round 2 of 3, claude-sonnet-5-6. Head 96fe084151, probed in headless Chromium only; WebKit and iOS are unchecked.

Round 1 findings:
- F1 closed. My probe: the read line moved 0 px on arrival, with and without focus, at 390 and 1280. A second arrival and scroll 0 rest on the builder's recorded run.
- F2, F3 and F4 closed, by reading the code; their cases rest on the builder's run.
- F5 closed (probe: '#' link).
- F6 closed for a commit change alone, open for a state or focus change (F8).
- F7 closed (probe: three nonce spellings all ran).
- Commit in the /design request: closed, except for an absent entry (F9).
- Full size: /frame is top-level with no opener (F10 is the remainder).

Safety: no leak found. From the card frame, top navigation was blocked, window.open gave null, parent.opener was null, and localStorage threw. Forged ready and mockup messages did nothing. In the full-size window, opener was null, the origin was opaque and storage was blocked. The page reads nothing from its URL or window.name.

claude.ai page: by reading the diff, the new behaviour is gated on hostConfig() or inert; no visible change found.

A blocking picture warning (two options share one picture) also drops focus, but the box is then disabled by design and the text stays; not filed.

No test edits in the two new builder commits (3a4b6648b6, 96fe084151). Passing suites were not replayed. Whether a PR record states the 'frames built by script' limit is unchecked, since the brief names no gh call.

Probes are in /tmp/claude-0/s/189281609060/scratchpad/rv2-hdt (probe.mjs, probe2.mjs, probe4.mjs).

## screens
Verdict: FAIL
- [Important] Open full size (GET /frame), 390 and 1280, light and dark. skills/waiting-page/host/core.mjs framePage, 'sandbox allow-scripts'. | Designs tab, Open full size on each of the 60 head docs/design/*.html files plus item 1263's two, compared with the claude.ai blob window of the same HTML. | Many mockups do not hold up full size. 390: 37 of 62 are shorter or wider than on claude.ai; 41 differ in size, text or inner frame height (21 identical). 1280: 35 are shorter. All affected files build inner srcdoc frames. Inside /frame each inner frame gets its own opaque origin, so contentDocument is null: frames stay 900 px (nested scrolling) and buttons inside them do nothing ('Show the 3 options' in stale-asks-sink and answered-sink; it works on claude.ai). Four files also throw: arbiter-ruling, c135-multi, page-ask-box, waiting-page. waiting-page draws three 150 px slivers. At 390, arbiter-ruling, page-ask-box and waiting-page are 836 px wide on a 390 screen. Item 1263's two mockups pass in all four cells. Proof: dr-c124/full-<w>-<theme>/result.json, mwp.png. CLASH: the finding wants the same content and working controls as claude.ai. The brief fixes the policy 'sandbox allow-scripts' for /frame. My pick: serve /frame from a separate origin that holds no key, without the sandbox, so inner frames share its origin (unmeasured). Never add allow-same-origin on the page's origin.
- [Important] Card when its mockup arrives, 390 and 1280, light and dark (page.html keepStill, readLine). | A card with item 1263's two mockups, reads held, then released. Pictured card title at the top of the screen, or scroll 0. | Content on screen still moves and stays moved. Each picture box grows from the reading note (150 px at 390, 189 px at 1280) to 480 px. The page holds only the focused element, else the topmost line. Lines under a picture move 330 px (390) or 291 px (1280): option letter, label, how, gain, lose. At 1280, 17 of 25 visible lines move, and at scroll 0 both View buttons move 291 px. When the two reads land apart, the other option's lines also jump 291 px and come back. The held line, a focused note, and a note in the next card stay at 0 px. The old page at 018bd91500 showed 291 to 728 px on the same probe. claude.ai moves nothing.
- [Important] Card when its mockup arrives, 390, light and dark (page.html markSample). | Mockup with data-sample, card head 'No. 9 / Your turn / waited 59 days', scroll 0. | The 'samples/mockup' badge is added on arrival and wraps to a second line. The card head grows from 22 to 48 px. The title and everything under it move 26 px, at scroll 0, with or without focus in a note below the screen. Proof: dr-c124/mbadge.png. 1280 does not wrap.
- [Important] Card, second arrival at a new commit, 390 and 1280, light and dark (page.html drawMocks). | Pictures shown, then a good /state read names commit 2. | The old pictures are replaced at once by 'Reading this design'. Both boxes drop from 480 to 150 px (390) or 189 px (1280) until the new read lands, then grow again. The held line stays at 0 px, but the picture the person looks at vanishes. With the title at the top at 1280, the option labels jump 291 px up and back. Keeping the old picture until the new one arrives would avoid both.
- [Nit] Card after a redraw to a shorter drawing, 390 (measured in light). | Commit 2 is a two-line mockup. | The box keeps the old 480 px height, mostly blank. A fresh load of the same drawing gives 150 px (390) or 189 px (1280). The fit script is older code; the in-place redraw reaches it.
- [Nit] Card and Designs tab, dark, 390 and 1280: 'Reading this design', 'This design was not read', 'This design is missing from the page.' |  | Each is a white box with black text on the dark page. The full-size window shows the same words on dark. The note document (noteDoc) is the existing one.
- [Nit] /frame window with an opener that sends nothing, all sizes and themes. |  | It says to open it with 'Open full size', which the person just did. It is not blank, so the brief is met.
- [Pre-existing] Full size of intercom-pane-a, intercom-pane-b, intercom-pane-controls, brake-pane-strip, brake-pane-bar-top. |  | Their inner frames are empty on claude.ai and on /frame alike: they load themselves by a relative URL. /frame also logs a CSP frame refusal.
- [Pre-existing] skills/waiting-page/tests/page.test.mjs, open(), the designData replace. |  | It uses a string as the replacement, so a mockup that holds '$' patterns corrupts designData. With all 62 mockups the claude.ai stand-in drew empty windows until I used a function in my scratch copy.
Probed: Head 96fe084151, headless Chromium only, Worker route() under its real headers. No Safari and no real phone. Suite cases 'hosted designs|served page': 39 pass, 0 fail, 0 skipped.

Verdicts, as 390 light / 390 dark / 1280 light / 1280 dark:
- Card when its mockup arrives: FAIL / FAIL / FAIL / FAIL
- Designs tab and viewer: PASS / PASS / PASS / PASS (loaded pictures match claude.ai)
- '#' link in a mockup: PASS / PASS / PASS / PASS (13 real mockups with a visible link, plus a synthetic one; frame and outer scroll kept)
- Open full size, item 1263's two: PASS / PASS / PASS / PASS
- Open full size, every docs/design file: FAIL / FAIL / FAIL / FAIL
- States in words (reading, not read, missing, window with no message, no opener, reload): PASS / PASS / PASS / PASS
- claude.ai page unchanged against 70fb5e8d36 and 018bd91500: PASS / PASS / PASS / PASS (pixels and list DOM identical)

Round 1: F1 not fixed in full (findings 2 to 4). F2, F3, F4, F7: suite cases only. F5 fixed. F6 fixed (suite; typed note and focus held in my probe). The commit contract (a lagging view): suite case only. Safety: suite cases only.

House rules: label_once hits are 'recommended' (same on claude.ai) and 'bar' (fixture title, data). No CSS change in the diff.

Method notes: item 1263's two mockups are not in the head tree; I read them from 865958665b. Fonts were refused on both sides of the full-size comparison. No mockup for this step beyond claude.ai as reference. Screenshots and data: /tmp/claude-0/s/189281609060/scratchpad/dr-c124/
