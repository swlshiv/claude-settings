# Notes sweep, Dec 7 2026

`ledger.csv` has one row per note file in `docs/notes/` and per slugged line of `docs/debts/notes.md`, read on main at the sweep. Columns: id, where (`note` or `oldline`), verdict, evidence. An old-file id `L<n>` is that line's number on main at the sweep.

Verdicts: `delete-dup` (a named keeper carries every term of it), `delete-obsolete` (the problem is fixed or moot on main, with evidence), `keep`, `unsure` (kept), `debt` (flagged, not moved), `unreviewed` (arrived after the reviews).

How a delete was reached: a weaker model (Haiku) proposed it; a second Haiku pass re-checked each part against main; then a separate reviewer read a set of the confirmed deletes (every dup, every old-file line citing a PR, and a random set) against main, and each failure was kept. That reviewer ran on Haiku, not Sonnet, and the lane's own reads found it wrong on about one in eight of the deletes it passed. So only a delete that the lane itself also read against main is in the pull requests; every other proposed delete is held, and its row says so. A keep row from the first reviews was not re-checked. Unsure means keep. Git history holds every deleted line and file.

Not deleted on purpose: two sighting lines of the lease-push debt (`classifier-refuses-lease-push, third` and `, fourth`), the deletes the reviewer failed, the deletes it did not read, one note whose slug a decision still cites, and seven batches whose re-check output was missing.

Source of the proposals: branch `archive/notes-sweep-out` (Windows run, Dec 7).

Until-past sample (read only, nothing deleted): 40 of the 1,422 items whose Until date was before Dec 7 2026, drawn with Python random.seed(1207) and random.sample. Provably done 2, still real 9, unprovable 29. An Until date means re-check, not delete (owner, 18:57 CST Dec 7).
