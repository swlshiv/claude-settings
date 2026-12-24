# Code scanning on files that never ship

## The ruling

Owner, 2026-12-06 14:28 CST, page item 1001 (code scanning alerts on files that never ship), option D. The owner's words: "Your combined route: a one-time clean up, a designer prose rule, cheap lints, and a path ignore for mockups once shipped code is proven scanned". Ruling `own-1001-d-combined-route` records it. It confirms the route in the owner's 2026-12-06 13:28 CST words, `own-1001-none-cleanup-prose-lints`.

The owner's ruling lists four parts:

- A one-time clean up of the alerts on mockups.
- A designer prose rule: prose-only guidance for designers who write HTML.
- Cheap lints that find these alerts and clean them.
- A path ignore for mockups, once shipped code is proven scanned.

Option D on page item 1001 gives the order and the detail:

1. Stop mailaudit's GitHub Pages site from serving `docs/`. The owner's words do not name this step (`own-1001-d-combined-route`). Ruling `own-1027-b-leave-pages-as-is` answers it: leave Pages as it is. So this step does not happen.
2. A one-time clean up of the mockup alerts. Option D counts 115 in mailaudit and 12 in claude-settings, from a 13:36 CST Dec 6 read.
3. A prose rule for designers who write HTML. Text goes in with `textContent`. A value read from the URL hash only picks from a fixed list. No object key or function name comes from it.
4. Cheap lints aimed at the rule ids that fire in mockups.
5. A path ignore for design folders, set through a repository property. One scan proves it: shipped paths (`src/`, `index.html`, `app/`, `skills/waiting-page/page.html`) are still scanned.

The path ignore waits on that proof. Step 5 names the scan.

The owner's reason for the path ignore: shipped design code still gets the proper security scans on main and in front-end production (`own-1001-none-cleanup-prose-lints`). The same ruling records his doubt that the alerts were a real problem.

## Bulk dismissal grant

Owner, 2026-12-05 23:09 CST, page item 1002 (who may dismiss code scanning alerts in bulk), option b. Ruling `own-1002-b-session-dismisses-after-grant` records it.

A session may dismiss code scanning alerts in bulk only after an owner grant. The grant names:

- the repo,
- the folder,
- the reason.

Each dismissal carries a comment. The session then lists what it did.

The cost shown with option b: a wrong filter dismisses real alerts. Each one must then be reopened by hand, one alert at a time.

The general rule that a grant covers only the act it names is `outcomes-grant-covers-named-act` in `CLAUDE.md`.

Option D names no bulk dismissal. Whether the one-time clean up dismisses alerts in bulk is not decided.

## GitHub Pages

Owner, 2026-12-06 15:52 CST, page item 1027 (whether mailaudit's GitHub Pages stops serving `docs/`), option B. Page item 1027 closed at 16:02 CST that day with that choice. The owner's words: "Leave Pages as it is; the clean up, prose rule and lints of option D go ahead". Ruling `own-1027-b-leave-pages-as-is` records it.

- No change to mailaudit's GitHub Pages settings.
- No Actions deploy.
- The public `docs/` mockups stay.

The ruling expects fewer code scanning alerts once the clean up and the path ignore land.

Page item 1027 is answered: Pages stays as it is. That closes option D's first step.

## What it protects

The outcome: shipped design code keeps its security scans on main and in front-end production. What protects it now: the path ignore waits until shipped code is proven scanned.

## Not decided

- Who runs the one scan that proves shipped paths are still scanned. Option D names the scan, not who runs it.
- Where the designer prose rule lives.
- Which rule ids the cheap lints cover, and where they run. Option D aims them at the rule ids that fire in mockups.
- Whether default setup honours the path ignore. Page item 1001 calls this unknown.
- Whether to add an ignoreChecks entry for CodeQL in `.github/stamp.json`. Option D makes it optional, and it loosens a gate.
- Whether the one-time clean up dismisses alerts in bulk. If it does, the grant form applies.
- Whether a path ignore counts as a bulk dismissal under the grant form. Option D does not say.
- Which repos the route applies to. The ruling names none. The page item's audit read (13:36 CST Dec 6) found it holds in claude-settings and banchi and fails in mailaudit, whose GitHub Pages site serves `docs/`.

## Reopen when

- Shipped code is proven scanned. That unlocks the path ignore.
- A bulk dismissal is planned. Then the grant form applies.

Kind: process
Home: docs/decisions/code-scanning-non-shipped.md
