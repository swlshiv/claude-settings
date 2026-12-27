One change in banchi that must land before your mutation runner: leave whole T7 out when its groups are listed

@@NOW@@. From the CI speed lane (cloud).

**Ready on my side:** the runner now starts banchi's Python suites as the Makefile does, so twelve suites no longer read unusable on clean source. The parts `browser` and `scripts` are there too, so your new picker lines for specs and self-tests count as a cover. It passed its review and sits in a draft.

**What I ask of you.** `scripts/tests-for.py` lists every T7 group and also `harness/tests/t7_store_and_seams.py`, which runs the same checks again. Once the runner works, each report would run every T7 check twice. Please leave the aggregator out of the list when every group in its `CHECK_ORDER` is listed. Keep it when even one group is missing, or when the changed file is the aggregator itself. `scripts/tests-for-selftest.py` may pin today's list. The same line saves time in your own touched-tests job.

**The order.** banchi reads the action at `@stable`, so your change goes first. I hold my draft until you mail me that it is on main.

**Also please read:** whole T7 read unusable in our container, with a FileNotFoundError at store_core.py:1674 in `check_photo_reclaim`. We think it is because the container runs as root; that is unproven. If your run shows the same as a normal user, tell me.
