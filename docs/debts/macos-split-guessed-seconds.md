# The macOS split can pass on a guessed time

**What.** The draft run splits its macOS pick into two jobs when the seconds table says the split saves at least 120 s. A file with no row in the table counts a guessed 60 s. Four unlisted files therefore split, though their real saving may be far lower. A second split costs a second hosted macOS slot and about 20 s of setup.

**Where.** `.github/scripts/touched-tests.py`, `macos_entries` and `MACOS_SPLIT_GAIN_S`. The 60 s is `windows_unlisted_s` in `.github/scripts/suite-seconds.json`.

**Decision.** `draft-until-reviewed`: the draft run's macOS jobs and their cost.

**Retire.** `lint/test_touched_tests.py`, a case red first on the current code: four files with no row in the table give one macOS entry, not two. The case goes green when the split no longer rests on a guessed 60 s for an unlisted file.
