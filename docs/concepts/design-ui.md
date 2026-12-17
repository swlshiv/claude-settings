# Concept: design-ui

Design-ui covers screens, mockups, designers, and design review. A member belongs here when its subject is how a screen is designed, mocked up, drawn, rendered, shot or reviewed. That includes the designer and design reviewer agents and this repo's own screen layout calls. Another repo's own screen calls are not on this page. Each ruling or record that governs those subjects is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

## Members

- record: design-agents
- record: design-skills
- record: ux-house-rules
- record: mockup-home
- record: blind-briefs-use-a-template
- record: shoot-is-one-shared-command
- record: render-browser-no-keychain
- record: page-item-design
- ruling: own-756-design-reviewer-sonnet
- ruling: own-776-a-design-reviewer-lines
- ruling: shoot-touch-widths-423c
- ruling: press-row-narrow-reflow
- ruling: page-rows-depart-520
- ruling: reply-form-close-first
- ruling: page-pics-grow-phone
- record: feel-fix-waits-device-check

## Rulings

<!-- concept-rulings:begin -->
Built from store commit 888e6c8e1b9446a8c21ce3bb83e3affcad8fd4a4

Built from records commit f9bde97a5455e9494f81fece10079c9037f068e7

- owner, 2026-11-13T18:24:00-06:00: `"a"` — store own-776-a-design-reviewer-lines, step model-layout-to-table
- owner, 2026-11-13T14:01:00-06:00: `"for design reviewer move it to sonnet high"` — store own-756-design-reviewer-sonnet, step model-layout-to-table
- owner, 2026-11-09T23:26:00-06:00: `"Coordinator 2026-11-09 23:26 CST, option (a): rows depart from main's 520 px rule at 521-637 wide. This fixes design finding 5 on main."` — store page-rows-depart-520, step notes-fix-page
- owner, 2026-11-09T21:26:00-06:00: `"the images are so small in the artifact cockpit."` — store page-pics-grow-phone, step page-pics-fill-card
- owner, 2026-11-09T13:09:33-06:00: `"a"` — store reply-form-close-first, step notes-fix-page
- owner, 2026-11-08T18:39:13-06:00: `"a"` — store press-row-narrow-reflow, step notes-fix-page
- owner, 2026-11-08T10:20:00-06:00: `"c"` — store shoot-touch-widths-423c, step shoot-touch-per-size
- record, 2026-11-04: Design agents, ruling text: `Owner, 2026-11-04 07:56 CST (Cockpit item 204 a): the design reviewer runs beside review round 1, on the first built head, so design fixes ride the normal revie…` — design-agents, no step
- record, 2026-10-10: Design skills on screens, ruling text: `Owner, 2026-10-10: three third-party skills apply to any repo with screens.` — design-skills, no step
- record, 2026-11-01: House UX rules live in docs/design/, ruling text: `` The UX rules that every repo with screens shares, beyond the three third-party sets, live in `docs/design/`. `` — ux-house-rules, no step
- record, 2026-11-02: A mockup that a waiting item or a roadmap step names lives in the design folder, ruling text: `Git is each artifact's home (owner ruling fb-1458-1, 2026-11-02 14:58 CST, option A).` — mockup-home, no step
- record, 2026-10-26: A blind design brief is built from a template, ruling text: `Owner, 2026-10-26 22:58 CDT, on the mailaudit Duo mockups: "not a single one of them tried to break the mold".` — blind-briefs-use-a-template, no step
- record, 2026-10-17: One shared command takes every repo's screenshots, ruling text: `Owner, 2026-10-17: build one screenshot script in this repo.` — shoot-is-one-shared-command, no step
- record, 2026-12-02: A test browser never asks for the owner's keychain, ruling text: `Two parts.` — render-browser-no-keychain, no step
- record, 2026-11-01: A design picture is checked when the item is written, ruling text: `An item write whose picture the page would refuse, or would draw as a thin strip, is refused at write, with the page's own sentence.` — page-item-design, no step
- record, 2026-11-01: A feel-fix closes only after a device trial, ruling text: `A feel-fix is a change to how a screen feels: its motion, touch, timing or scroll.` — feel-fix-waits-device-check, no step
<!-- concept-rulings:end -->
