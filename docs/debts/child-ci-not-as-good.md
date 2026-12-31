# Child repo CI is not yet as good as claude-settings CI

**What.** The owner asked that child repos have "just as equally good CI" (owner, 2026-12-21 about 23:25 CST, relayed to this session; the words are relayed, not typed here). No record on main or on the roadmap branch holds this ask. The compliance list of 2026-12-21 19:57 CST shows CI runs on pull requests in 2 of 7 rolled-out repos. The other 5 run CI only by hand.

**Where.** The CI workflows of each child repo that the compliance check reads.

**Decision.** `action-pins-follow-sessions` (a child repo's CI runs the same claude-settings tools as a local session).

**Retire.** Closed when every rolled-out child repo runs CI on pull requests and a check shows it. No test file yet.

- **Outside the table.** It tracks the state of the child repos' workflows as a whole, and names no single shared source that the table lists.
