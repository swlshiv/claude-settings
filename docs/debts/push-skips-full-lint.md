# A lane fix push runs only the touched suites, so CI finds the other lint failures

**What.** On PR 4964 a lane pushed fix after fix while running only the suites it touched, and CI then found a different lint failure each time: four pushes, four red runs, about 25 minutes each. The builder's own `cheap-lints --diff origin/main` run read unknown on 8 of 47 checks, one of them the time-pinned check that later failed. Seen: 2026-12-17 x1

**Where.** The lane flow: `bin/cheap-lints --diff origin/main` is a manual step, and no hook asks for a passing run on the head before a push to a lane branch.

**Decision.** none

**Retire.** A push to a lane branch is refused or warned when the head's `cheap-lints` run holds an unknown or a fail. No runnable test shows this yet, so the closing PR names its test or cites a run with `Retire-run:`.
