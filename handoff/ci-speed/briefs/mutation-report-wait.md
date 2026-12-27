# Lane mutation-report-wait: two planted faults hold a child's whole run for 26 minutes

Prior work: bin/item-search --prior-work mutation report slow suites per mutant changed lines job time -> none (total: 0) | pull requests: unknown to the search
Push to: lane/mutation-report-wait
Asked by the local banchi session, mail 9844a810a4a5, 21:55 CST Dec 26, 2026. Decisions first: mutation-ci-report-and-replay,
mutation-report-scores-suites, hang-stop, ci-job-caps.

Measured in swlshiv/banchi (job mutation-report, step "Report the catch share of the changed lines"):
- run 52046147570, job 160926187524: 2 mutants, 2 killed, 02:45:23Z to 03:11:59Z, 26 min 36 s. The known-defect replay after it: 60 s.
- run 52043741274, job 160918381791: 2 mutants, 1 killed, 02:22:21Z to 02:42:39Z, 20 min 18 s.
- run 52046679328, job 160927892331 (six files, server/match.py and server/capture_server.py among them): over 65 min and still running at
  21:55 CST, while every other job of the run ended in 15 min. A whole run counts as ended only when this job ends.

Cause, read in hooks/mutate_shared.py `_replay_in` on origin/main (check it yourself):
- a control run starts every selected suite once on clean source before any mutant runs, so a file that most suites reach costs a whole
  test run first, also when one quick suite kills every mutant;
- a mutant's own suites run one after another, so with fewer mutants than cores the other cores stand idle, and a survivor pays the sum
  of all its suites.

Acts. Each keeps the meaning of the score: only an assertion red of a suite that is green on clean source kills.
1. Run a suite's control only when its answer is needed: when it went red on a mutant (one control per suite, kept). Judge what else the
   control gives today (the `unusable` list, the quickest-first order, `no suite is green on the clean source`) and say in the plan how each stays true or
   what its new words are. A survivor whose suites were all green needs no control: a suite that is green on the mutant is green for its reason.
   Judge the one gap: a suite that is red on clean source by another case and red on the mutant.
2. Spread the (mutant, suite) pairs over all cores. A mutant's first kill stops its other suites (the code has a way to stop a run's group).
3. An order that finds the kill early with no control run: the suites nearest to the changed file first (its own suite by name, then the fewest product files
   reached), or seconds from a file that the repo already keeps. Judge which one needs no new file.
4. Print one line per finished pair group so a reader sees it moves.
5. Judge only, and say what you find: whether the job may stand outside `all-jobs-passed` for a manual run. The known-defect replay in it must stay
   required (that decision). A cap on time is out: the owner ruled hang stops only (decision hang-stop).
The same function serves `--replay` and `--known-defects`: their answers must not change.

Files: hooks/mutate_shared.py, hooks/mutate_guard.py only for its text, hooks/test_mutate_replay.py and hooks/test_mutate_ci.py for the cases,
actions/mutation-report/action.yml only for its description, the cost section of decision mutation-ci-report-and-replay.
Proof: the suites; and a fixture repo with 8 suites of 2 s each and one mutant that the first suite kills: before and after, wall seconds and suites
started. Banchi's own time after the merge is read from its next runs.
