# UX checklist

Copy this list once for each changed screen, at each size and theme it ships in. Mark each line
pass or fail. A fail is a finding. Give the rule id, the screen, the size and the theme. The rules
and their checks are in `principles.md`. A line marked (guidance) is advice: its fail is a note, not a
finding. A line marked (not adopted) is no rule: skip it, and file nothing.

Screen: ____ Size: ____ Theme: ____

- [ ] ux-press-moves-nothing (not adopted): skip; this line is no rule.
- [ ] ux-order-holds-still (guidance): After an act on one row, do the other rows stay in the open list and keep their order? If that row left, did the next open row, if any, take its slot?
- [ ] ux-unknown-is-not-empty: Do a failed read and an unknown state each show their own words? Is each empty state one sentence and one control? With no data, are filters hidden? After a filter empties the list, do filters show with a clear control?
- [ ] ux-statements-are-true (guidance): Is each promise in the copy true of the product now?
- [ ] ux-machine-text-hidden (guidance): Is each code, path, id and server text behind a closed disclosure?
- [ ] ux-no-dead-end (guidance): Does each refusal, error and end page have a control that leads on?
- [ ] ux-keep-what-was-made: Is typed input still there after close, back, a tab change and a return?
- [ ] ux-control-earns-place: Does each control change something, and does each disabled one say why?
- [ ] ux-press-reads-as-press (guidance): Does each press look like a press at rest (an edge, a fill, or a link's color; a phone's bar button passes), and does each off press look off and give its reason as ux-control-earns-place says?
- [ ] ux-one-plain-name: Do the nav label and page title match? Does each act keep one name, each icon one meaning, and each enum value a label?
- [ ] ux-icon-reads-at-once: Does a reviewer who has not read the code name the act of each icon-only press, with no tooltip shown, and is that what the press does? Write each act down: the orchestrator compares them.
- [ ] ux-label-once: Does each label, status word and count show once, with shape or colour in each other place? Does `label_once.py` print nothing, or only hits that are data? Does no one fact (a count, a stop or a status word) show twice on the screen? Per-row acts and states, and equal numbers for different facts, pass.
- [ ] ux-fewest-words: Does a reviewer find no sentence that a shorter one would carry, no word split across lines, and no label, button or heading that wraps awkwardly?
- [ ] ux-estimate-tilde: Does each estimate in a figure show "~" on screen, with "about" in its accessible name and not on screen?
- [ ] ux-a11y-floor (guidance): Is each `a11y.md` CI check that the repo runs green (for native iOS, the XCUITest audit runs only where the repo turns it on), and do its hand checks pass? Is contrast measured on the ground as drawn, a tint over a tint and opacity included?
- [ ] ux-a11y-floor (touch size) (guidance): Are touch targets 44 by 44 CSS px on touch screens and 24 by 24 CSS px for a mouse? The axe check covers only 24 px, so 44 px on touch is a hand check.
- [ ] ux-answer-at-press: Does the answer to each press show at the control that was pressed, or beside it? (The reason of a refused save may show in a notice that names the act.)
- [ ] ux-opens-where-pressed: Do details, forms and tools each open under or beside their press, in the page, as a screen, as a phone's bottom sheet or as a centred window? Does no side panel open over content or push it aside? A side navigation menu passes as navigation, and so does a pane that is always part of the page.
- [ ] ux-error-beside-what-failed: With each error forced, does a failed item's error sit beside that item, and does no error cover usable work? A form's error summary or a page-wide banner passes when it covers nothing usable, and so does a phone's own alert that must be answered first. A refused save may give its reason in a notice that names the act.
- [ ] ux-long-run-stops: For each run that takes more than a few seconds, is there a Stop control that ends it?
- [ ] ux-all-is-well: Does a status summary name only what is not normal, or say "All is well." when nothing is?
- [ ] ux-thumb-zone: On each phone layout, can a thumb reach the main input and the main action? (Phone layouts only.)
- [ ] ux-haptics-feel-substantial: On a device with haptics, does each control that changes a value, such as a slider, stepper or toggle, give a haptic on a change? If not, does the design record say why? (Devices with haptics only.)
- [ ] ux-act-shows-at-once: While a save is held, does each act show its result, and does the next act work? (An act that `ux-wait-has-reason` lets wait shows that it runs, not its result.)
- [ ] ux-saves-keep-order: Does the second save of one thing go out only after the first is answered?
- [ ] ux-refused-save-returns: Does a refused save undo its own act on screen, with the reason at the act or in a notice that names it, while the other saves go on?
- [ ] ux-saved-means-saved: While a save is held, does no word or mark say that the server has it? (A toggle whose own name is "Saved" may change.)
- [ ] ux-undo-reaches-unsent: Where an act offers Undo, does it work while the save is still out?
- [ ] ux-wait-has-reason: Is each act that waits one of the five kinds, does it show that it runs, and do the other acts still work? Does no paid or sent act show as done before the answer, and does nothing say "deleted" before it?
- [ ] ux-route-trips-budgeted: Does a test hold the count of database trips of each route that this screen reads?
- [ ] ux-screen-requests-budgeted: Does a test hold the requests that this screen makes when it opens?
- [ ] ux-works-when-script-fails: With JavaScript off, and with WebGL off, are the content and the main action reachable, or does the page say what is missing and lead on?
- [ ] ux-lost-scene-recovers: After a forced context loss, does the canvas show words, and does a WebGL scene return on restore? A WebGPU scene needs the words only. (3D pages only.)
- [ ] ux-still-scene-draws-nothing: After the first frame, while the scene rests, does the count stay 0? It counts `draw*` and `multiDraw*` calls on WebGL, including those on the object `getExtension` returns for `WEBGL_multi_draw`, and `GPUQueue.submit` calls on WebGPU. (3D pages only.)
- [ ] ux-canvas-has-words: Does each canvas that carries information have a name, a text equivalent and keyboard acts? Is each other canvas hidden from assistive technology, with aria-hidden="true" in the DOM?
- [ ] ux-scroll-stays-native: Do the wheel, trackpad, Space, Page Down and arrow keys each move the page by their usual step, with no section that holds the scroll? A modal's own scroll area, kept inside it with `overscroll-behavior`, passes.
- [ ] ux-forced-colors-hold: In forced-colors mode, do each control, edge, focus ring and state show?
- [ ] ux-full-height-fits: Does each `vh` or `lvh` value in the changed CSS, found with `grep -E '[0-9]l?vh'`, have an `svh` or `dvh` declaration on the same property, after it?
- [ ] ux-vitals-measured: In a mobile lab trace, are LCP, INP (or Total Blocking Time) and CLS "good"? Where field data at the 75th percentile exists, is it "good" too? Does a late load move no content the person is reading or about to press, and does a loading area keep its loaded size?
- [ ] ux-feature-baseline-or-fallback: Does each new feature that the browser target does not cover sit behind a feature test, with a fallback seen working?
- [ ] ux-text-zooms (guidance): At 200% zoom and a larger browser default font size, does web text grow and lose no content?
- [ ] ux-gap-on-parent: Does each flex or grid parent space its children with `gap`, with no child margin between siblings? Are the gaps between rows of one group equal, and does each larger gap sit only between groups? A `margin-inline: auto` or other one-item offset passes. Prose and flow margins outside flex or grid pass.
- [ ] ux-row-edges-line-up: Do the end marks of the rows in one list share one edge, with no end mark wrapping?
- [ ] ux-row-controls-share-height (guidance): Do the controls in each row share one height and one text line? A text area beside a button, or a phone label that wraps, passes.
- [ ] ux-control-beside-area (guidance): Does each control sit next to the area it changes? Is each element between them the same in every state of the control?
- [ ] ux-layout-primitives: Is each page region built from a named layout primitive (stack, cluster, sidebar, grid, center)?
- [ ] ux-component-reads-its-box (box): Does each shared component that this change touches change shape from a container query, not the screen width?
- [ ] ux-variant-extends-home: Does each variant extend its shared component with a modifier, a custom property, a parameter or a style, and not a copy?
- [ ] ux-component-reads-its-box (breakpoints): Does each container breakpoint that this change adds change the component's shape?
- [ ] ux-fluid-tokens: Is each clamp() that this change adds a token read, in the shape `tokens.md` gives? A raw clamp() that the repo's own record rules for passes.
- [ ] ux-swift-same-intent: In Swift, does each stack set its own spacing, with no child padding to space it from a sibling? (Swift screens only.)
