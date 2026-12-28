# UX house rules

Read this file before you write UI in a repo with screens. Each rule states only what Vercel
web-interface-guidelines, impeccable and frontend-design do not state. Ruling: record
ux-house-rules (house UX rules). A repo's own design records can add to a rule, never cancel it. Before you lay out a screen,
also read [`layout.md`](layout.md). An entry marked Guidance is not a house rule.

## ux-press-moves-nothing

Not adopted, not a house rule: a miss is no finding (record ux-house-rules; owner, 2026-11-06
13:11 CST, item 183 option b). A press may move rows (owner, 2026-12-27 16:18-16:22 CST: "Yes, if it
looks good"). That the motion is short, calm and never in the way of the next press is the design
record's reading. The order of rows is in ux-order-holds-still. A late load that shoves the page is a
fault in ux-vitals-measured.
Check: none, while not adopted.
Source: banchi D118 (a press never moves other content) and D313 (nothing moves unless moved);
home `SPEC.md` "Look and feel" (owner, 2026-10-11); q_max D-684 (a pick moves nothing beside
it); ios-adblock `ios/App/AdBlockApp.swift` (the state icon has a fixed frame).

## ux-order-holds-still

Guidance, not a house rule: a miss is advice, not a finding (record ux-house-rules).
A list keeps a plain, predictable order, so the person reaches the next open row without a hunt
and no other row changes its order. An act may move the row it acted on out of an open list,
such as a sent card that sinks to Answered. Then the next open row, if any, takes its slot. No
other row leaves the list, and the other rows keep their order until the person sorts again.
Check: act on a row. Pass when no other row leaves the open list and the other rows keep their
order among themselves. If the acted-on row left, pass only when the next open row, if any, took
its slot. Fail when the acted-on row moved to another place in the same open list. The rows that
close its gap and the rows that make room where it lands may shift with it, in their order (owner,
2026-11-06 16:47 CST, item 313 a). A count badge or section header that the sink shifts may shift
too (owner, 2026-11-06 17:19 CST, item 318 a).
Source: banchi D181 (order is taken once, a sale keeps it) and D263 (a sort press re-sorts,
nothing else jumps); owner, 2026-11-06 16:47 CST, item 313 a (a sent card may sink).

## ux-unknown-is-not-empty

A screen shows loading, failed, unknown, empty and loaded as different states. An empty state is
one sentence that says what fills it, and one control that fills it. A list that has no data yet
hides its filters. A list that a filter emptied keeps its filters, and its one control clears the
filter.
Check: force a failed read and an unknown state. Pass when neither shows as empty, zero or done.
Then empty each list. Pass when it shows one sentence and one control. With no data, the filters
are hidden. When a filter emptied it, the filters show and the control clears the filter.
Source: q_max D-255 (never assert an unreached state) and D-233 (a failed history read says so);
ios-adblock `ios/App/AdBlockApp.swift` (`BlockerRow` has its own error and unknown states);
banchi `CLAUDE.md` "Register" and `docs/DESIGN.md` `EmptyState`; q_max `specs/ux-plan-b.md` B2
(owner confirmed, 2026-09-29).

## ux-statements-are-true

Guidance, not a house rule: a miss is advice, not a finding (record ux-house-rules).
Screen copy claims only what the product does and what the owner confirmed.
Check: pass when each promise (a search scope, a feature, a figure, a trust line) is true now.
Source: joyous `docs/design-brief.md` move 6 (no unsourced claim); sillage
`docs/product/screens.md` (search copy promises notes that search does not read); q_max
`docs/rules/ui-primitives.md` W1 (the weights screen's claim matches whether the blend runs).

## ux-machine-text-hidden

Guidance, not a house rule: a miss is advice, not a finding (record ux-house-rules).
A code, a path, a record id or raw server text shows only in a closed disclosure.
Check: pass when each visible string is in the person's words, and machine text is behind a
"What the server said" disclosure under a plain sentence.
Source: banchi D196 (no screen string names a mechanism) and D269 (machine words hide behind a
disclosure); q_max D-640 (an error never shows the server's raw reason).

## ux-no-dead-end

Guidance, not a house rule: a miss is advice, not a finding (record ux-house-rules).
Each refusal, error and end page has a control on that screen that leads on: a fix, or another
way such as a phone number.
Check: pass when each one has that control. Prose that names a place is not a control.
Source: q_max D-261 (a refusal names a reachable fix) and D-226 (offer the destination, not
prose); joyous `docs/design-brief.md` move 4 (no dead end, offer a call) and record
custom-tour-booking (an unknown link shows Book a tour and the phone).

## ux-keep-what-was-made

Input that a person made and that no server can return survives leaving and coming back.
Check: type, then close, go back, change tabs and leave the app. Pass when the input is still
there on return.
Source: q_max D-399 (a screen with unrecoverable input stays mounted); sillage
`docs/product/screens.md` (Close discards the review, so `ReviewDraft` keeps it) and
`docs/design/system.md` (edit mode keeps the other answers).

## ux-control-earns-place

A control that changes nothing on a view is absent, and an expected control that is off says why.
Check: pass when each control changes something on its view, and each disabled control gives
its reason on hover and on focus.
Source: q_max D-675 (a filter shows only where it changes something). q_max `specs/ux-plan-b.md`
B2 (a disabled button says why; owner confirmed, 2026-09-29). banchi `docs/DESIGN.md` (the spend
button is absent, not disabled, until its preflight answers).

## ux-press-reads-as-press

Guidance, not a house rule: a miss is advice, not a finding (record ux-house-rules). A press looks
like a press at rest, and a press that is off looks off. Its reason shows as ux-control-earns-place
says.
Check: at rest, each press shows an edge, a fill or the color of a link, and its words or icon. A text
link and a phone's bar button pass. No press looks like a plain label or a dull block. Each off press is flat and quiet, and gives its reason as
ux-control-earns-place says. Pass when so.
Source: the design record's reading of the owner's picture 1 (2026-12-27 15:37 CST): a wide, dark
press with only a dollar sign, which looked off. Not his words.

## ux-one-plain-name

Each screen and each act has one plain name, and each icon has one meaning.
Check: the nav label is the page title. An act keeps one name on every screen. An icon keeps one
meaning. Each enum value shows a label. Pass when all four hold.
Source: q_max D-582 (one plain name for each screen) and `docs/rules/ui-primitives.md` NAME1
(one act gets one name).
banchi `docs/DESIGN.md` UX-118 (one icon, one meaning) and `CLAUDE.md` "Register".

## ux-icon-reads-at-once

An icon stands alone only when the person reads its act at once. A risky press whose icon does not
read at once carries a word beside it. A risky press is one that spends money or cannot be undone.
Check: a reviewer who has not read the code names the act of each icon-only press, with no tooltip
shown. Pass when the act that the reviewer names is what the press does. The orchestrator compares them.
Judge icon by icon: a clear icon stays alone, even on a risky press, such as a sale mark or a trash
icon that reads at once.
Source: owner, 2026-12-27 16:18-16:22 CST: a word on the risky presses, and each icon judged on its
own; he said the sale mark looks right, and the trash icon is pretty good for delete. Owner, 2026-12-27
15:37 CST, picture 1: bare icons side by side. That the icons are three, and that one did not say its
act, is the design record's reading, not his words.

## ux-label-once

A label, a status word or a count shows once on a screen. Each other place shows it by shape or colour.
Check: run `python3 ~/.claude/lint/label_once.py` on the `.html` files that `bin/shoot` writes. A
second showing is a hit. Pass
when it prints nothing, or when each hit it names is data, not a label. A word in a sentence passes.
The script reads words only, so a count or a stop that shows twice is a hand check: the reviewer
names each one. Pass when no one fact (a count, a stop, a status word) shows twice on one screen.
Per-row acts and per-row states pass, and two equal numbers for different facts pass.
Source: owner, Oct 26 20:40 CDT, on the waiting page ("Blocking", "Upcoming" and "Whenever" three
times or more: too much verbiage). Owner, 2026-12-27 15:37 CST, pictures 1 and 6: he sent them. The
repeats the design record reads in them (a count and a stop said twice) are the design record's
reading, not his words.

## ux-fewest-words

Each label and sentence uses the fewest words that still say the thing, and no word splits across
lines and no label, button or heading wraps awkwardly.
Check: at each changed size, read each label and sentence on the screen. Pass when a reviewer names
no sentence that a shorter one would carry, no word breaks mid-word, and no label, button or heading
wraps awkwardly.
Source: owner, 2026-12-27 15:37 CST: brevity and text wrapping. Owner, 2026-12-27 16:18-16:22 CST: yes
to fewest words. The reading that no label, button or heading wraps awkwardly is the design record's.

## ux-estimate-tilde

An estimate in a figure shows "~" on screen, and a screen reader hears "about". This covers figures,
not prose.
Check: search each changed screen's figures, such as its money, times and counts, for an estimate.
Pass when each estimate in a figure on screen starts with "~", for example "~$4.50" or "~20 min",
no figure shows the word "about" before a number, and a screen reader reads each one with "about".
Source: owner, 2026-12-27 19:01 CST: "you can always use ~ instead of the word about in my design
language". The limit to figures and the screen-reader half are the design record's reading.

## ux-a11y-floor

Guidance, not a house rule: a miss is advice, not a finding (record ux-house-rules).
Each screen meets the accessibility floor in `a11y.md`.
Check: run the CI check in `a11y.md` on the changed screens, at each size and theme they ship in.
For native iOS the check is the XCUITest audit, which is optional: run it only where the repo turns it on.
Pass when each CI check the repo runs is green and the hand checks there pass. Contrast is measured
on the ground as drawn: a tint over a tint, and opacity, count.
Source: q_max D-648 (contrast floor); banchi `app/tests/gallery.spec.ts` (axe on the kit);
sillage `CLAUDE.md` (axe reads contrast as incomplete under jsdom, and a placeholder passes axe);
ios-adblock `ios/App/AdBlockApp.swift` (Dynamic Type). Banchi design system, section 5 (the
ground as drawn).

## ux-answer-at-press

The answer to a press shows where the press was.
Check: press each control that gives an answer, such as a count, a message or a state change.
Pass when each answer appears at the control that was pressed, or beside it. The reason of a refused save passes in a
notice that names the act (`ux-refused-save-returns`), since the person has moved on by then.
Source: banchi D118 and UX-058, q_max D-640.

## ux-opens-where-pressed

Nothing slides in from a side edge as a panel, over the page or beside it. Details, a form or a tool open under or
beside their press, in the page, as a screen, as a phone's bottom sheet, or as a centred window. A side
navigation menu passes as navigation.
Check: press each control that opens something: a card, a row's details, a form, a tool, a list of
choices. Pass when each one opens in one of those places. A side panel that opens over content or pushes it
aside fails, unless it is the navigation menu. A pane that is always part of the page passes.
Source: owner, 2026-12-27 15:37 CST, picture 3: he dislikes the side shelf that the plus opened, and
dislikes that shelf throughout the app. The shelf's size is the design record's reading. Owner,
2026-12-27 16:18-16:22 CST: yes to nothing coming in from the side, forms and tools too. The bottom
sheet, the screen and the centred window are the design record's reading, not his words.

## ux-error-beside-what-failed

An error shows beside the thing that failed. One failed item's error stands beside that item. A banner
or summary that covers usable work fails. A form's error summary, or a page-wide failure, may stand at
the top of its page when it covers nothing usable.
Check: force each error state on each changed screen. Pass when a failed item's error sits beside
that item, and no error covers a control, a field or content that the person can still use. A form's
error summary or a page-wide banner passes when it covers nothing usable. A phone's own alert passes when
the person must answer it before the next act. A refused save may give its reason in a notice that names
the act (ux-refused-save-returns), when the notice covers nothing usable.
Source: owner, 2026-12-27 15:37 CST, picture 6: he finds an overtly large banner error unwelcome.
The banner's covering of the tiles and the last capture is the design record's reading of picture 6.

## ux-long-run-stops

A run that takes more than a few seconds shows a Stop control.
Check: for each run that takes more than a few seconds, look for a Stop control that ends it.
Source: q_max D-319.

## ux-all-is-well

A status summary names only what is not normal. When nothing is not normal, it says "All is well."
Check: pass when a status summary lists only the items that are not normal. With no such item, it
shows "All is well." and no other item.
Source: home `SPEC.md`.

## ux-thumb-zone

On a phone layout, the main input and the main action sit in reach of the thumb.
Check: phone layouts only. Pass when a reviewer who holds the phone in one hand reaches the main
input and the main action with the thumb.
Source: sillage `docs/design/system.md`.

## ux-haptics-feel-substantial

An app on a device with haptics considers a haptic on controls that change a value, such as
sliders, steppers and toggles, so the change feels substantial.
Check: devices with haptics only. Pass when each control that changes a value, such as a slider,
stepper or toggle, gives a haptic on a change. Pass also when the screen's design record says why
it does not. The design reviewer checks it.
Source: owner, 2026-11-01 12:18 CST, in chat: "apps should consider integrating haptics on
things like sliders to make it feel substantial".

## Saves and speed

The screen never waits for the server. Owner, 2026-12-27 19:42 CST: "assuming optimism" everywhere, since the save
"should be in the back end while it feels zippy for me". [`saves.md`](saves.md) holds the test for these rules and the
code to read first.

## ux-act-shows-at-once

An act shows its result at the press and saves behind the person, so the next act never waits for a save.
Check: hold the save's answer, act, then act again. Pass when both results show before any answer. A
press that is dropped or refused because a save is out fails. An act that `ux-wait-has-reason` lets wait passes.
Source: degen record stored-write-queue (a tap changes the screen at once and a queue sends it); banchi
`app/src/writeLine.ts` (a screen's line of saves).

## ux-saves-keep-order

Saves of one thing reach the server in the order of the presses, so the last press is what stays.
Check: act twice on one thing while the first save is held. Pass when the second save goes out only after the first is
answered. Two saves out at once can arrive in either order.
Source: banchi `app/src/writeLine.ts` (one save at a time, in press order).

## ux-refused-save-returns

A refused save puts back what its act changed and says why, at that act or in a notice that names it, so the person can act
on it. The other saves go on.
Check: act on two things, then refuse the first save. Pass when the first act is undone on screen with its reason, and the
second save still goes out and stands.
Source: degen record stored-write-queue (a refusal undoes that one change); banchi `app/src/OrdersWalkPane.tsx` (the row
goes back, with a toast).

## ux-saved-means-saved

No word or mark says that the server has an act before the server has answered, so the person can trust it.
Check: hold the save and read the screen. Pass when no "saved", "sent" or "deleted" shows until the answer. A toggle whose
own name is such a word, such as a bookmark that reads "Saved", may change at the press.
Source: degen `ChatSaveModel.swift` (the toast says "Chat saved" only when that save no longer waits to be sent).

## ux-undo-reaches-unsent

Where an act offers Undo, the Undo works while the save is still out or not yet sent, so a wrong press costs nothing. An act
that `ux-wait-has-reason` makes wait is not covered.
Check: hold the save, act, then undo. Pass when the screen shows the undo at once, and after the answers the server
counts the act as not done. A history may keep both.
Source: banchi `docs/specs/undo.md` section 10 (a sale still in the line is cancelled, one in flight is reversed).

## ux-wait-has-reason

An act waits for the server only when the person would be misled if it did not. Five kinds of act wait: one that moves
money, a paid run, a send to an outside service such as a shop, a delete with no way back, and an act whose result only
the server can make, such as a sign-in, an import or a preview. The screen says at the press that the act runs, and every other act
on the screen still works.
Check: list each act that waits. Pass when each is one of the five, shows that it runs, and leaves every other act on the
screen working. An act of the first four kinds
that shows as done before the answer fails, with one exception: a delete may hide its row at once, and says "deleted" only
after the answer.
Source: degen records stored-copy-first (adding a source and the Telegram login wait) and stored-write-queue (a delete
hides at once and goes out from the queue).

## ux-route-trips-budgeted

A route makes the same number of database trips however much data it reads, so a screen stays fast as the data grows.
Check: a test runs each route that a screen reads at two data sizes. Pass when the count of trips does not grow. A repo with no database is n/a.
Source: q_max D-716 (speed has two budgets) and `harness/query-budget.mjs`; banchi `harness/tests/t7/read_budget.py`.

## ux-screen-requests-budgeted

A screen asks for each thing once when it opens, and a request waits for another only when it uses its answer, so the
screen opens as fast as its data allows.
Check: a test opens each screen and lists its requests. Pass when no address, query included, shows twice, and a request that
starts after another one uses its answer. The next page of a list and a read after a save pass.
Source: q_max D-716 (speed has two budgets) and its `BUDGET-<screen>` checks in `harness/browser/verify.test.mjs`.

## Browser and 3D

These rules cover any page that runs in a browser, from a static web app to a full 3D site. Each one
cites a standard or platform source, not an owner repo (record ux-house-rules).

## ux-works-when-script-fails

When JavaScript, WebGL or WebGPU is off or fails, the person still reaches the content and the main
action, or a page that says what is missing and leads on. A blocked script or a failed load never leaves
the person on a blank page.
Check: open each changed route in a Playwright context with `javaScriptEnabled: false`, then in
Chromium launched with `--disable-3d-apis`. Pass when the content and the main action are reachable,
or the page names what is missing and has a control that leads on.
Source: [GOV.UK Service Manual, progressive enhancement](https://www.gov.uk/service-manual/technology/using-progressive-enhancement);
impeccable `harden` and `overdrive` give it as advice with no check.

## ux-lost-scene-recovers

When the GPU drops a 3D scene, the person sees words that say so, and the scene comes back when the GPU
returns.
Check: on the page, call `loseContext()` and then `restoreContext()` on the `WEBGL_lose_context`
extension. Pass when the canvas is never blank without words, and the scene returns after restore.
For a WebGPU scene, call `device.destroy()`, which is final. Pass when the canvas shows the words;
the scene does not return, so check the words only.
Source: [MDN, WebGL best practices](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_best_practices)
("Budget VRAM conservatively": handle `webglcontextlost`).

## ux-still-scene-draws-nothing

A 3D scene that does not move draws no frames, so it does not spend the person's battery.
Check: before load, add an init script that wraps every method whose name starts with `draw` or
`multiDraw` on both `WebGLRenderingContext` and `WebGL2RenderingContext`, and counts each call. Also
wrap `getExtension`, so the object it returns for `WEBGL_multi_draw` gets the same wrap: the
`multiDraw*` methods live there. Let the scene draw its first frame, then reset the counter and let the scene rest for five seconds. Pass when
the count stays 0 after the reset, and a camera move or a resize draws again. For a WebGPU scene, count
`GPUQueue.submit` calls the same way. A DevTools trace is the human view.
Source: [three.js manual, rendering on demand](https://threejs.org/manual/en/rendering-on-demand).

## ux-canvas-has-words

A canvas or 3D view that carries information has a name and a text equivalent, and each act in it
works from the keyboard. So a person on a screen reader or a keyboard gets what the view shows. A
canvas that carries no information is hidden from assistive technology.
Check: axe cannot read inside a canvas, so this is a hand check. Tab to the view and through each act
in it, with a screen reader on. Pass when the reader gives the name and the text, and each act works
without a pointer. Read the DOM: each other canvas has aria-hidden="true".
Source: [WCAG 2.2 Understanding 1.1.1, non-text content](https://www.w3.org/WAI/WCAG22/Understanding/non-text-content.html);
WCAG 2.1.1 (keyboard).

## ux-scroll-stays-native

Scroll moves the page at the person's pace, so they can read and find their way. Motion linked to scroll follows the scroll, and never holds,
slows or snaps the page.
Check: scroll each changed route with the wheel, a trackpad, Space, Page Down and the arrow keys. Pass
when each input moves the page by its usual step, and no section holds the scroll. A modal's own
scroll area, kept inside it with `overscroll-behavior`, passes.
Source: [Nielsen Norman Group, Scrolljacking 101](https://www.nngroup.com/articles/scrolljacking-101/)
("scrolljacking leads to more user pain than benefits").

## ux-forced-colors-hold

In forced-colors mode, such as a Windows contrast theme, each control, its edge, its focus ring and its
state stay visible. So a person who uses a contrast theme can see and use each control.
Check: in Playwright, call `page.emulateMedia({ forcedColors: 'active' })` and capture each changed
screen. Pass when each control, edge, focus ring and state shows. A cue made only of `box-shadow` or a
gradient fails, because the browser removes it.
Source: [MDN, forced-colors](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/forced-colors).

## ux-full-height-fits

A full-height region fits the visible phone screen, with the browser bars shown or hidden, so its bottom content and actions are never under the bars.
Check: find each `vh` or `lvh` value in the changed CSS with `grep -E '[0-9]l?vh'`. Pass when each hit has an `svh`
or `dvh` declaration on the same property, declared after the hit, which overrides it. An `svh` or
`dvh` value needs no check: it is the fix.
Source: [web.dev, the large, small and dynamic viewport units](https://web.dev/blog/viewport-units).

## ux-vitals-measured

Each changed route's Core Web Vitals meet the "good" lines on web.dev in a mobile lab trace and, where
it exists, at the 75th percentile of field data. The person gets a page that loads, answers a press and
holds still on a real phone.
Check: record a lab trace of the changed route on a mobile profile. Pass when LCP, INP (or Total
Blocking Time in the lab) and CLS meet web.dev's "good" lines. Where field data at the 75th percentile
exists, it must also pass. Field data is in CrUX through PageSpeed Insights, or the repo's own field log.
A load that finishes late moves no content the person is reading or about to press, and a loading area
keeps its loaded size.
Source: [web.dev, Web Vitals](https://web.dev/articles/vitals) (the "good" lines, and the 75th
percentile for field data) and [web.dev, Total Blocking Time](https://web.dev/articles/tbt) (the lab
TBT line); impeccable `optimize` gives the lines as advice with no check. The late-load part is the
design record's reading of the owner's answer of 2026-12-27 16:18-16:22 CST (a press may move rows),
not his words.

## ux-feature-baseline-or-fallback

A web feature outside the repo's browser target runs only behind a feature test, with a fallback the
person can use. So the page works in the browser the person has.
Check: the repo's browser target is in its browserslist or design record, and a repo with no target
uses Baseline Widely available. For each new CSS or JavaScript feature in the diff that the target does
not cover, read its status on webstatus.dev. Pass when the feature sits behind `@supports` or a feature
test, and the fallback was seen working. To see the fallback, invert the `@supports` test or force the
feature test false, then use the page. A browser-name check fails.
Source: [web.dev, Baseline](https://web.dev/baseline); impeccable `overdrive` asks for a working
fallback, with no check.

## ux-text-zooms

Guidance, not a house rule: a miss is advice, not a finding (record ux-house-rules).
Web text zooms to 200% and loses no content, and it grows with the browser's default font size. So a font
size is never in px without a repo record.
Check: zoom each changed route to 200% at its smallest width, and raise the browser's default font size.
Pass when no content is clipped or lost, and the text grows.
Source: [MDN, font-size](https://developer.mozilla.org/en-US/docs/Web/CSS/font-size) (a `px` size ignores
the browser's default font size); WCAG 1.4.4 (resize text).
