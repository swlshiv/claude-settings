# What in a public repo is not a leak

## The ruling

Owner, 2026-12-03, 17:04 CST, on a proposed scrub: "like this is a cry wolf scenario + unnecessary work".

Owner, 2026-12-03, 17:23 CST: "i dont feel keen on wanting a scrub there's too much best practices that occur earlier to make one in my view"

Owner, 2026-12-05, 21:47 CST, waiting-page item 991 ("none of these"), on whether names of work tools and work items that the old ledger sheets on this public repo carry should be removed or kept: "I'm pretty sure I literally have a ruling on file describing my stance on what actually is considered private or not, and this is not at all a concern of my privacy standards"

Owner, 2026-12-16, 21:47 CST, on whether to remove the unredacted group plans (an employer name and link, client names, billing figures) from the branches that still hold them, after a redacted copy reached the record branch: he picked "b: leave them" and wrote "this is fine dismiss it".

- A local folder path in a public repo is not a leak.
- A machine user name in a public repo is not a leak.
- A work tool name in a public repo is not a leak.
- A work item name in a public repo is not a leak.
- No scrub removes any of these four.
- The unredacted group plans stay as they are: on the ledger branch `ledger/sim-manager`, its archive `archive/ledger-sim-manager`, and in the history of lane branch `lucidity-plans-move` (commit 5d47800e92).
- No check refuses a local folder path or a machine user name.
- Secrets stay out: tokens, keys and passwords. This is as it is today.

## Why

- A check on paths or user names fires on normal work, so it would cry wolf. A guard that fires when nothing is wrong is spent (decision `guard-that-cries-wolf-is-spent`, rule `verification-cry-wolf-guard-is-spent`).
- The repo already holds these. 43 tracked files on main hold the owner's user name. No check refuses a local path today. A scrub would rewrite text the repo already accepts.
- The trigger: Windows found 53 of 223 files on the public ledger branch that hold a local folder path with the Windows user name. Windows proposed a scrub and a name check in the push tool. The owner declined a scrub, and no check.
- The trigger, 2026-12-05: the old ledger sheets on this public repo carry work tool names and work item names. The owner's ruling above covers them too.
- The trigger, 2026-12-11: a lane copied the group plans from the ledger branch to a new public branch before a full read. No guard is built against that copy: the source is public on the same repo, so a copy exposes nothing new.

## Extends

Decision `child-list` (owner, 2026-11-25 14:27 CST): private repo names and ids may appear in this public repo. This ruling adds local paths, user names, work tool names and work item names to that thought. It does not change `child-list`.

## Amends

Decision `repo-kind-and-caution`: its public caution level has the act "Keep tokens, passwords, keys and personal data out of commits, pull requests and artifacts." In `lint/layout.json`, that act now says a local folder path or a machine user name is not personal data. The unknown level holds the same act, so it carries the same words.

Open: `lint/layout.json` does not yet say that a work tool name or a work item name is not personal data. A builder adds those words. This is not a Markdown change.

Open: whether a check should read work tool and work item names is not ruled. It needs the owner's ruling.

## Does not cover

- Secrets. Tokens, keys and passwords stay out, even when one sits inside a path. Decision `waiting-data-in-repo` holds the export's refusals for these. It also refuses an email address, a phone number and a postal address. This ruling does not change those refusals.
- Any other personal data. This ruling covers only local folder paths, machine user names, work tool names, work item names, and the unredacted group plans on the branches named above.

## Outcome

The outcome protected: no secret reaches a public repo. What protects it now: the waiting-page export's scan (decision `waiting-data-in-repo`). It covers that export only, and it reads shapes, not meaning, so a secret can pass. Its Known limits name the gaps. No check protects a local folder path or a machine user name, by design.

Kind: process
Home: docs/decisions/public-paths-no-scrub.md
