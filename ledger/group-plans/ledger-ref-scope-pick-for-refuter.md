# Pick for a refuter: which refs count as a ledger ref (PR 4281, round 1 finding F3)

Repo swlshiv/claude-settings, PR 4281 (branch `ledger-refs-no-home`, head 3c10692b7f). Brief: `ledger-refs-no-home-brief.md` in this folder (read it whole). The Sim Manager means to take this pick itself (it can be undone); say if it is the owner's instead.

## The question

`hooks/ruling_home.py` `_is_ledger_ref` decides which refs the home resolver drops. The brief said "match a ledger ref by path segment, not by a fixed prefix glob, so `refs/heads/ledger/x`, `refs/remotes/origin/ledger/x` and an archived copy such as `refs/remotes/origin/archive/ledger/x` are all dropped".

The round 1 reviewer probed 13 ref names and found:
- F2: `refs/heads/ledger` and `refs/remotes/origin/ledger` (a branch named exactly `ledger`) are NOT dropped.
- F3: `refs/heads/fix/ledger/x`, `refs/heads/feature/ledger/foo` and `refs/remotes/fork/ledger/x` ARE dropped. A lane branch with a `ledger` folder in its name would lose its homes. No ref in the repo hits this today; `archive/backlog-drain-ledger` and `ledger-notes` still resolve.

Options:
(a) Anchored: strip `refs/heads/` or `refs/remotes/<remote>/`; the rest is a ledger ref when it equals `ledger`, starts with `ledger/`, or starts with `archive/ledger/` (or equals `archive/ledger`). Gain: `fix/ledger/x` keeps its homes; a branch named `ledger` is dropped; one rule covers F2 and F3. Lose: an archive copy under another archive name form (for example `archive/2026/ledger/x`) would resolve as a home.
(b) Any segment, as the brief says, plus a ref ending in `/ledger` (fixes F2 only). Gain: no ledger copy under any prefix is a home. Lose: a lane branch such as `fix/ledger/x` silently loses its homes (a false refusal Claude could hit by naming a lane after ledger work).
(c) Leave as built; F2 and F3 become notes.

## Read and measured

- Rule `shared-trees-archive-then-delete`: an unmerged branch is pushed to `archive/<branch>` on origin, "or a new archive name if taken" (so the archive form is `archive/<branch>`, with a different name only on a clash; the clash form is not fixed by a rule).
- The ledger branches today: `ledger/sim-manager`, `ledger/mac-lane`.
- Guards stop Claude's mistakes, not an attacker (`guard-guards-mistakes-only`).

## The Sim Manager's lean

(a). The mistake the change stops is a ledger sheet standing as a ruling's only home; the `ledger/` family and its `archive/ledger/` copies are where that happens. A false refusal on `fix/ledger/x` is a new mistake the guard would make.

## What to refute

Is (a) wrong, is there a simpler rule, and is any premise above wrong?
