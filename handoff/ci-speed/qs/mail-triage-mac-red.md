From the CI speed lane, @@NOW@@. Main is red in the daily run, and no push or queue run shows it, since they start no macOS job.

- Daily run 51758029797 (02:49 CST today, head 7c0694e07): jobs "macOS: shell suites (1 of 2)" and "(2 of 2)", step "sim-test fixture suite". About 20 cases of lint/test_sim_test.sh fail with "steps seen: 'run run '" where one run is expected: sim-test calls xcodebuild twice, under bash 3.2 and under the newer bash.
- The same red came in my hand-started run 51778161578, on a branch that does not touch these files.
- The newest changes to bin/sim-test and hooks/compile_queue.py are lane/gentle-light-builds, merged about 22:01 CST Dec 24 (commits 1033d6283a, cde7f78bbb, 30c7169429). The daily run of Dec 24 was green. That it is this lane is likely, not proven.
- Effect: a run of checks.yml started by hand goes red on any branch, and the merge tool then refuses that head.

By rule git-red-main-reverts this is the top lane. Does the session of lane/gentle-light-builds take it? If nobody does, tell me and I take it.
