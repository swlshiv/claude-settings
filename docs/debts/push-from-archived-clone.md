# push-from-archived-clone

- **What.** A session worked and pushed from a clone whose origin repo was archived (`swlshiv/q_max`, 2026-12-23). The live repo was `compassdc/q_max`. Nothing told the session before the push was refused, and it then told the owner the change could not land.
- **Where.** No guard reads whether a clone's origin repo is archived.
- **Decision.** none
- **Retire.** A check refuses work on a clone whose origin repo is archived, or names the live repo. Its case goes in `hooks/test_guard.py`.
