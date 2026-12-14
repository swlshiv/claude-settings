# A mod can ship that the real host refuses to load

**What.** No check loads a mod through the real host. Each mod's tests use a fake host, so a module the host refuses can pass them and merge. The session-board mod did not load from 2026-12-05 to 2026-12-13: it registered `on("tool.call")` twice without a matcher, so the usage brake, `/board` and `/safe-stop` never ran. A first fix passed the tests and still did not load, because it passed `$` to an inner function. `claude plugin validate mods/session-board` refused both forms.

**Where.** `mods/` and the CI workflows.

**Decision.** `usage-brake` (the usage brake rides the session-board mod).

**Retire.** A check runs `claude plugin validate` on each mod and fails on a refused module. It exits 77 where `claude` is not installed. `mods/test_mods_load.test.mjs` shows it.

Seen: 2026-12-13 x1
