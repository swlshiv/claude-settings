# Code scanning on files that never ship

## The ruling

Owner, 2026-12-06 14:28 CST, page item 1001 (code scanning alerts on files that never ship), option D. The owner's words: "Your combined route: a one-time clean up, a designer prose rule, cheap lints, and a path ignore for mockups once shipped code is proven scanned". Ruling `own-1001-d-combined-route` records it. It confirms the route in the owner's 2026-12-06 13:28 CST words, `own-1001-none-cleanup-prose-lints`.

The route has four parts:

- A one-time clean up of the alerts on mockups.
- A designer prose rule: prose-only guidance for designers who write HTML.
- Cheap lints that find these alerts and clean them.
- A path ignore for mockups, once shipped code is proven scanned.

The path ignore waits on that proof. The ruling does not say what proves it.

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

Route D names no bulk dismissal. The ruling says page item 1001 decides whether one is needed.

## GitHub Pages

Owner, 2026-12-06 15:52 CST, page item 1027 (whether mailaudit's GitHub Pages stops serving `docs/`), option B. The owner's words: "Leave Pages as it is; the clean up, prose rule and lints of option D go ahead". Ruling `own-1027-b-leave-pages-as-is` records it.

- No change to mailaudit's GitHub Pages settings.
- No Actions deploy.
- The public `docs/` mockups stay.

The ruling expects fewer code scanning alerts once the clean up and the path ignore land.

Whether GitHub Pages stops serving `docs/` is a separate settings act. Route D does not cover it. Page item 1027 holds that question.

## What it protects

The outcome: shipped design code keeps its security scans on main and in front-end production. What protects it now: the path ignore waits until shipped code is proven scanned.

## Not decided

- What "proven scanned" means, and who proves it.
- Where the designer prose rule lives.
- What the cheap lints check, and where they run.
- The form of the path ignore, and which files it covers.
- Which repos the route covers. Only mailaudit is named, in page item 1027.
- Whether any bulk dismissal is needed under route D.
- Whether a path ignore counts as a bulk dismissal under the grant form.

## Reopen when

- Shipped code is proven scanned. That unlocks the path ignore.
- The owner rules on mailaudit's GitHub Pages (page item 1027).
- A bulk dismissal is planned. Then the grant form applies.

Kind: process
Home: docs/decisions/code-scanning-non-shipped.md
