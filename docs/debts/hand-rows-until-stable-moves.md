# The roadmap hand rows stay until stable moves

- **What.** The Standing sessions hand rows on the roadmap ref stay until `stable` moves. The roster no longer reads them, but old installs read them until they reinstall. Then Triage replaces them with one pointer line.
- **Where.** The Standing sessions section of `CLAUDE.md` on `origin/roadmap`.
- **Decision.** `lease` (the roster is derived from the hat leases).
- **Retire.** After `stable` moves and sessions reinstall, Triage replaces the hand rows with one pointer line. `hooks/test_session_start.py` must hold a roster case that reads no hand row, and it must pass.
