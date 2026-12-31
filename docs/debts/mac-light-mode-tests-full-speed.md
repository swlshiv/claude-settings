# Light mode slows a Mac's compiles but runs its tests at full speed

**What.** Status: open. On a Mac, brake mode light slows each compile (`taskpolicy -b`), then runs the tests at full speed. The reason given is that a screen test waits on fixed 45 s limits, and a slowed run could fail them (decision `machine-load-brake`, Modes). So light mode does not lighten a test run. The owner thought light slowed everything (owner, 2026-12-28 11:20 CST: "i had no idea the mac allows tests at full speed i imagined it slowed everythign down, do save that as a debt"). He also never approves a test that can fail under load or on a fixed time limit (owner, same message: "i never approve of tests that could fail under load conditions / arbitrary time requirements like these anyways"). The fixed limits are the gap: they keep light mode from slowing tests.

**Where.** `hooks/compile-shims` (the `xcodebuild` and `swift` shim), `BUILD_PRIORITY` in `hooks/compile_queue.py`, and the fixed screen-test limits that `bin/sim-test` runs under.

**Decision.** `machine-load-brake` (the machine-load brake), the Modes bullet.

**Retire.** Tests that load cannot fail through a fixed wall-clock limit, and light mode that slows the test run too, with a case that pins it. Or the owner's ruling to keep full-speed tests, recorded in `machine-load-brake`.
