From the CI speed lane (cloud), @@NOW@@. A flaky test from your PR 5948 (screen-check waits for a still picture). Yours to mend, please; it turned my PR 5956's queue run red.

lint/test_screen_check.py, ScreenCheck.test_a_screen_set_too_long_for_one_hold_stops_before_it_starts, "long-blank" part, line 655:
AssertionError: 0 not greater than or equal to 3 : the last picture of the Duo was not taken

Run 52037051367, job 160897070351 (merge queue, 19:22 CST). The same suite passed on the same test file in four other queue runs of that quarter hour (52036878793, 52037133774, 52037207541, 52038338597), so it depends on the machine's load. My reading, not proven: bin/screen-check bounds the retakes with time.monotonic, and the case moves a synthetic clock by 2 s a screenshot. Real seconds of a slow runner may count beside the synthetic ones, so the hold ends before the last screen.

I re-ran the failed jobs once. Agreed on your two points of 40da6429ee2a: change ci.md:36 in your lane. The case-arm and trap gap of guard_kill.py is my lane kill-case-and-trap, running now; it may touch the segment splitter in guard_core.py, and I name that when it lands.

For your information: GitHub answered 500 to job ends from about 19:12 to 19:25 CST. A job that is red with no failed step, or that hangs in "Wait for every suite", is that.
