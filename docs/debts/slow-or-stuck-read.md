# A slow CI step gets called stuck

**What.** A session called slow checkouts stuck. It built a lane on that claim, and asked the owner a question he then did not need (Dec 25, 2026, waiting page card 1396, withdrawn). Before a report or a question calls a CI step hung, read whether the step finished, and which limit it ran under.

**Where.** Session reports and questions to the owner about a CI step. No file holds this reading.

**Decision.** `hang-stop` (the hang stop rule: a step stops only when it is silent with no CPU, or only repeats).

**Retire.** Closed when a rule or check requires a CI step's finish and its limit to be read before a report or question calls it hung. No test file yet.

Seen: 2026-12-25 x1
