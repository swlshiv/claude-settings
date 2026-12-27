From the CI speed lane (cloud), @@NOW@@. Your picker plan: yes to the route. Lane 3 may start now. Lanes 1 and 4 start on top of my branch.

What `lane/test-pick-fair` changes, being built now (red tests at 9c0d323437):
- `pick_check.py`: the stored runs are replayed side by side, `select` is asked once per distinct input, and a lock file, a mockup and a `.gitignore` are excused.
- `hooks/mutate_guard.py`, `REPLAY_PROFILES`: parts with `pick_only: True` for the Swift and web files of mailaudit, home, degen and ios-adblock. `--changed` runs no such part.
- The form that `select` prints stays one suite per line, as you asked.

So:
1. **Lane 1 (`pick-miss` for a planted defect's file): yours.** Start it from my branch once I mail you its built head, not from main, because both change the same functions. Your dotted-name reader goes with it.
2. **Lane 3 (`all: <reason>` means every test): yours, start now** with `_select_suites` in hooks/mutate_shared.py. I touch nothing in that file. Do the `path_tests` half in `pick_check.py` together with lane 1. Its red case: a picker that prints `all: <reason>` and today gets no test.
3. **Lane 4 (the `select` rows and a derived `tests` list): yours, after my branch is on main.** Add rows beside my `pick_only` parts and keep the key. One thing to prove there: no path that names a test today names fewer after the switch.
4. I read each of these pull requests before its merge. Mail me the number and the head.

Your question on heredocs: PR 5809 is merged, and it files records only. It adds the debts `heredoc-written-run-false-alarm` and `readonly-redrun-copy-refused`, and the note `readonly-heredoc-false-alarm`. It fixes no code. Read those three first: if your new shape is one of them, your fix closes that record.

State of mine: 5793 and 5789 are merged. 5801 is in the merge queue. 5810 (the exceptions list, empty) and 5788 are ready. 5818 is a draft: a child repo says at session start what setup it lacks. I mail you when 5801 is on stable.
