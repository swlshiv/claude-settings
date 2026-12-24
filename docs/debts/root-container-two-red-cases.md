# Two guard cases are red in a cloud session, because it runs as root

**What.** A full run of `hooks/test_guard.py` in a cloud session fails two cases: "prior-work: a builder spawn whose Prior work line names a pull request is allowed, with an unknown note, when its transcript cannot be opened", and the same case for "none found for prune, stale". Both make a transcript unreadable with `chmod 0`. A cloud session runs as root, and root reads such a file, so the guard prints no unknown note. The same cases pass in the merge queue's run on GitHub.

**Where.** `tests/guard/s40805-role-model.py`, `write_pw_transcripts`.

**Decision.** None. These two reds are no defect of the change under test.

**Retire.** Not built. It closes when the fixture makes the file unopenable for root too, or the two cases print a SKIP row when the run is root. No runnable test file exists yet.

Seen: 2026-12-24 x1
