# Notes sweep, Dec 7 2026

`ledger.tsv` has one row per note file in `docs/notes/` and per slugged line of `docs/debts/notes.md`, read on main at the sweep. Columns: id, where (`note` or `oldline`), verdict, evidence. An old-file id `L<n>` is that line's number on main at the sweep.

Verdicts: `delete-dup` (a named keeper carries every term of it), `delete-obsolete` (the problem is fixed or moot on main, with evidence), `keep`, `unsure` (kept), `debt` (flagged, not moved), `unreviewed` (arrived after the reviews).

How a delete was reached: a weaker model (Haiku) proposed it; a second Haiku pass on the owner's word re-checked each part against main; the lane then read twenty of the confirmed deletes itself against main and kept the rest of the set only where two or more parts were checked, or a dup's keeper covered the terms. A keep row from the first reviews was not re-checked. Unsure means keep. Git history holds every deleted line and file.

Not deleted on purpose: two sighting lines of the lease-push debt (`classifier-refuses-lease-push, third` and `, fourth`), and seven batches whose re-check output was missing.

Source of the proposals: branch `archive/notes-sweep-out` (Windows run, Dec 7).
