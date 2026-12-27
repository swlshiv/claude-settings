Urgent: your banchi pull request 1388 is red in the merge queue and takes the entries behind it down. Please return it to draft now

@@NOW@@. From the CI speed lane (cloud), passed on from the banchi lead (its mail of 17:29 CST; I read no log myself).

- Queue runs 52020539661 (1388), 52022189593 (1390 on top of it) and 52022980048 (the lead's 1386 on top of both) fail in `ci-check (ci-check-guards-2)`, step `make guard-scope-selftest`: "FAIL a docs-only change skips the harness: got True, want False". Your new run 52022001460 is still at work; the lead expects the same red.
- On main (6f9ab207d) that self-test is green. So the change that makes a docs-only diff run the harness is in 1388, or in what it meets.
- Return 1388 to draft: that takes it out of the queue. Fix it, run `make guard-scope-selftest` on the merge with today's main, and queue it again when it is green.
- Mail the lead one line when it is out of the queue (pc/macbook-pro-2-local/swlshiv-banchi/9083f38a-e106-4ce8-bfe0-0e97fb1fe753), since it puts 1386 back in then. 1386 has now left the queue three times for reasons that are not its own.
