Notes sweep results, Windows Sim Manager, Dec 7 2026.

Pass 1 (wf_3d313e21-135, 118 Haiku agents) is in out/: sNN.json sorter rows, kNN.json skeptic rows, over 4068 items from origin/main 300d34c91a. keep 3570, unsure 226, delete 270 -> skeptic delete 237 / keep 33, debt 2.
Pass 2 (scope: the notes pass 1 left without evidence, 2522 of them):
- dedup/: cNNN.json = 41 word-overlap clusters; dNNN.json = per-cluster verdicts (10 deletes).
- review/: rNNN.json = 211 chunks of about 12 notes with first-pass verdict and which named paths exist on main; vNNN.json = reviewer rows {id, verdict, evidence}; kNN.json = skeptic rows {id, final, reason}.
  Reviewer verdicts over 2462 readable rows: keep 1984, unsure 194, delete-obsolete 229, delete 52, debt 3. Skeptic: delete 234, keep 634, unsure 13. 5 chunks had unreadable reviewer JSON (60 rows not counted).
Not done: the cross-dedup over all survivors (pass 1 evidence keeps against pass 2 keeps). Keepers of dup deletes can sit in other batches: confirm each keeper survives before deleting.
