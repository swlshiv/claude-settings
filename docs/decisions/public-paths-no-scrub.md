# A local path or user name in a public repo is not a leak

## The ruling

Owner, 2026-12-03, 17:04 CST, on a proposed scrub: "like this is a cry wolf scenario + unnecessary work".

Owner, 2026-12-03, 17:23 CST: "i dont feel keen on wanting a scrub there's too much best practices that occur earlier to make one in my view"

- A local folder path in a public repo is not a leak.
- A machine user name in a public repo is not a leak.
- No scrub removes either one.
- No check refuses either one.
- Secrets stay out: tokens, keys and passwords. This is as it is today.

## Why

- A check on paths or user names fires on normal work, so it would cry wolf. A guard that fires when nothing is wrong is spent (decision `guard-that-cries-wolf-is-spent`, rule `verification-cry-wolf-guard-is-spent`).
- The repo already holds these. 43 tracked files on main hold the owner's user name. No check refuses a local path today. A scrub would rewrite text the repo already accepts.
- The trigger: Windows found 53 of 223 files on the public ledger branch that hold a local folder path with the Windows user name. Windows proposed a scrub and a name check in the push tool. The owner declined a scrub, and no check.

## Extends

Decision `child-list` (owner, 2026-11-25 14:27 CST): private repo names and ids may appear in this public repo. This ruling adds local paths and user names to that thought. It does not change `child-list`.

## Amends

Decision `repo-kind-and-caution`: its public caution level has the act "Keep tokens, passwords, keys and personal data out of commits, pull requests and artifacts." In `lint/layout.json`, that act now says a local folder path or a machine user name is not personal data. The unknown level holds the same act, so it carries the same words.

## Does not cover

- Secrets. Tokens, keys and passwords stay out, even when one sits inside a path. Decision `waiting-data-in-repo` holds the export's refusals for these. It also refuses an email address, a phone number and a postal address. This ruling does not change those refusals.
- Any other personal data. This ruling covers only local folder paths and machine user names.

## Outcome

The outcome protected: no secret reaches a public repo. What protects it now: the secret refusals in decision `waiting-data-in-repo`. No check protects paths, by design.

Kind: process
Home: docs/decisions/public-paths-no-scrub.md
