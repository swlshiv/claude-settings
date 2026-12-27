# A note counts its sightings and expires

## The ruling

A note is a finding Claude is not likely to hit in normal work. Each note carries `Seen: YYYY-MM-DD xN`: the date of its last sighting and how many times it was seen (README of the notes folder holds the form).

- A repeat sighting edits the line: N goes up and the date is today's. Only a repeat sighting refreshes the date.
- So a second sighting restarts the note's 30 days. The note stays a note at any N (ruling `own-note-twice-stays-note`, owner 18:28 CST Dec 24, 2026, card 1358 option A; it overturns card 358, two sightings).
- A note becomes a debt only after a real problem. `check_record_slugs.py --promote <slug>` then moves it to a debt file and deletes the note file. The debt keeps the note's N (1 with no Seen line). A debt already at that slug takes one more sighting.
- A note expires when today is more than 30 days after its Seen date (`SEEN_EXPIRY_DAYS` in `lint/check_record_slugs.py`). On day 30 it still stands.
- A note with no valid Seen date is undated. It is listed apart and never expired, because it holds no sighting date to judge.
- `check_record_slugs.py` judges a note's Seen field when a note is added (a new note is dated no more than 30 days back) or edited (an edit may not lower the count or drop the field), and never judges age on an edit. It deletes nothing.
- `expired_notes` in the same file reads the note folder and returns the expired and the undated notes. The roadmap build prints one upkeep row from it, "notes expired or undated": the count of both, the split, and the oldest expired slug. The row never changes the exit code. Cost: at most one folder listing, and at most one file read per note, inside the build; no process start, no file written, no timer.
- Who deletes an expired note is not ruled here. A sweep that does is a separate act and needs the owner's grant, as any delete of records does.

Why: before the row, nothing read the notes, so an expired note stayed for ever. Measured 2026-12-06 by `expired_notes` run on `docs/notes` of main at bc113357de (`FIXED_TODAY` set to each date): 0 notes expired at 2026-12-17, 39 at 2026-12-18, 859 undated of 1,759 notes. Nothing read the notes before the row: `upkeep` in `skills/roadmap/build.py` read steps only, and `check_record_slugs.py` judged a Seen date only when a note was added.

Kind: process
Home: lint/check_record_slugs.py
