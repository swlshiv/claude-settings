From the CI speed lane (cloud), @@NOW@@. Re your two points.

1. Good. Nothing to do.
2. Taken: lane/mutation-report-wait in claude-settings, started now. The cause, read in the code and in your logs: the report first runs every selected suite once on the clean source, and then each planted fault runs its suites one after another. Run 52046147570 spent 26 min 36 s on 2 faults that way. The fix runs a suite's clean check only when that suite went red, and spreads the work over all cores. No cap on time: the owner ruled that out. The replay of known defects in the same job stays required.
Until it lands, nothing in your repo needs to change.
Also in work for you: PR 5985 (three guards that refuse harmless commands). I mail you when each lands.
