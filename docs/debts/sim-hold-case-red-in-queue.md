# A simulator hold case went red in the merge queue

**What.** On 2026-12-24 the merge queue dropped pull request 5624. Its queue run 51592434512 failed one job, "Linux: mutation CI and sim-test suites". The failing check was case 72 of `lint/test_sim_test.sh`: `--hold --for 1 -- CMD` with a CMD still running at 1 s. The case expects exit 124, the steps "boot shutdown", a shutdown of the Duo it booted, the lease given and the lock freed. The exit 124 check passed. The steps check failed, and the case does not print the steps it saw. Cases 1-71 and 73-80 passed. The cause is unknown: a timing miss in the test, or a missed shutdown in `bin/sim-test`.

Pull request 5624 changes no simulator file. The queue runs of pull requests 5671, 5680 and 5681, built on top of it, ran the same job and passed it. Whether case 72 ran in them is unchecked. The body of pull request 5680 says case 74 of the same suite also turned two merge queue runs red on Dec 24.

Harm: a red here drops an unrelated pull request from the merge queue and costs a re-queue.

**Where.** `lint/test_sim_test.sh`, case 72 (near lines 1048-1054). `bin/sim-test`, the `hold` branch (near line 486).

**Decision.** none.

**Retire.** Case 72 prints the steps it saw when it fails. The cause is found and fixed, and case 72 passes in the queue. Until then, if case 72 fails in the queue again, stop re-queueing and fix it. Runnable check: `lint/test_sim_test.sh`.

Seen: 2026-12-24 x1
