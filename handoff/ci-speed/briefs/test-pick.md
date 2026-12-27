# Lane `lane/test-pick-fair`: the test-pick check on child repos

Files: skills/ci-hygiene/pick_check.py and its tests, hooks/mutate_guard.py (`REPLAY_PROFILES` only) and its suite, lint/compliance_probes.py (`probe_test_pick` only).

Ids: run-a-4, run-b-3 (`no-rule` on paths that no child change can clear), and the time it takes.

1. **Swift and the other parts.** The mailaudit profile names only `*.test.mjs` as tests, so each Swift file reads `no-rule`; home has 50 such paths, degen 85 (Swift, web, scripts). No change inside the child can clear them. Give the profiles of mailaudit, home, degen and ios-adblock the parts their CI really has (read their workflows and Makefiles first). A Swift suite cannot replay on Linux, so a part may say it is for the pick check only: it must never make the mutation report claim that a Swift defect was caught. When the child's own `select` still names no Swift test for a Swift file, that is a true miss: keep it.
2. **Paths that need no test**: a `.gitignore`, a mockup under the layout's mockups folder and a lock file are not `no-rule`. Use the home that already excuses paths (`CHECKED_BY` or its neighbour); no second list. Each excuse has a case that shows a real source file beside it is still named.
3. **Time.** On banchi the check ran over 28 minutes and did not end, because it replays 20 changes one after the other. Measure where the time goes on banchi with three changes first. Make it finish sooner with the same answer: run the changes side by side (at most the number of cores), and ask the child's `select` once per distinct input. The output must be the same, line for line and in the same order, as the serial run: prove it on ios-adblock and q_max. State the measured before and after.
4. **`shared`** stays as it is in this lane. Report for degen how many of the suites that api.py picks really reach it (import or base class), if you can read that cheaply.

5. **The owner's ruling** `own-skills-ensure-tests-mapped` (saved on the waiting page, 17:47 CST Dec 24, 2026, card 1371, as a comment with no option picked). The store holds it in reported words: "the CI skill or the compliance check ensures that each repo's tests are split and mapped, so draft and ready runs are effective and quick." The check already grades both halves: mapped is `no-rule` and `missing-test`, split is `shared` and audit item 18's longest job. Give the ruling its home in the decision that owns the pick check (grep docs/decisions for `pick_check`), marked as reported words, with one line on which printed lines grade it. In skill ci-hygiene step 22, say in one sentence that the check is how the skill ensures it. Card 1371's own pick (does a draft run use the test map) stays open: add no row on it, and do not decide it.

Contract that the tests and the build share:
- The lines that `pick_check.py` prints keep their form and order. `select` prints one suite per line, as today: another session builds the shared test map on that form.
- A part for the pick check only is marked in `REPLAY_PROFILES` itself, by one key, and the mutation replay refuses or skips it by name. Name the key in the report.
- Side by side runs: at most `os.cpu_count()`; a change whose replay fails gives the same line as in the serial run; a stopped run leaves no child process behind.
- A subprocess stops on a hang, not on total time (`_nowindow.run_until_hang`, decision hang-stop).
- Other lanes edit lint/compliance_probes.py now (PR 5801, PR 5806). Touch `probe_test_pick` only.
