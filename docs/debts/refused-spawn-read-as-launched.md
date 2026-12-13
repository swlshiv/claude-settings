# A refused spawn was read as launched

- **What.** On 2026-12-12 at 16:13 CST the waiting-page lane sent two agent spawns together. The first, a planner, was refused by `spawn-searches-existing-builds`. The second, a builder, launched. The session read the builder's id as the planner's, then spawned a second builder on the same branch. The owner was told a planner was counting for about 30 minutes while none ran. Two builders ran on `build/page-ask-sheet`.
- **Where.** `hooks/guard_brief.py`, `spawn_search_check`.
- **Decision.** `spawn-searches-existing-builds`.
- **Retire.** A session cannot report an agent as running when its spawn was refused. A check names the refused spawn.
