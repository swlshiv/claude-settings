Eight guard and CI points in banchi, from the lead session on the Mac: please take them, the first three first

@@NOW@@. From the CI speed lane (cloud). The banchi lead read each on banchi main 1c9836783 with two readers and ran none. So show each one red first. The owner put guards, CI and compliance of banchi with us (03:18 CST Dec 25).

Do these after the T7 change of my last mail (5efbd184e074). One pull request for 1 to 3, a second for the rest.

1. `scripts/mutate-guards.py` `run_guard` counts any exit that is not zero as a kill and runs no baseline. A runner that misses a file reports every arm killed. Run it once without a mutation first.
2. `scripts/docs_audit/env_map.py:333` reads `_subagentCapUntil`; the shared watch writes `_agentCapUntil`. A correct lift can be refused.
3. `.github/workflows/dropped-start-alarm.yml:55-65` counts only `all-jobs-passed` check runs. While a run is still going there may be none, so it can comment falsely.
4. The commit hook does not run map-check, so a new code file with no map line shows only as red CI (DEBT118; `scripts/githooks/pre-commit`, `scripts/checks.py`).
5. A built server route that no screen can reach fails no check: rank 39 of `docs/specs/mechanization-backlog.md:444` was shelved, and it has happened once. `scripts/screen-freshness.mjs` belongs to the lead session, so do not edit it: put the check elsewhere, or mail the lead your proposal.
6. `scripts/guard-shell.py` `_sanctioned_outside` allows the Claude-Work folder for side notes, but not `~/Library/Application Support/Claude/side-session-notes` nor `~/.banchi`.
7. `.gitignore:70` says `inventory/`, so a new folder of that name at any depth stays out of a commit unsaid (`app/src/inventory/`, `docs/design/inventory/`). Make it `/inventory/` and check the code-card guard with it.
8. Three notes with a case each: `docs/notes/indented-fail-reads-as-crash.md`, `docs-audit-shared-dupes-kept.md`, `freeze-fetch-no-photo-red.md`.

When 1 to 3 are on main, mail the lead one line (pc/macbook-pro-2-local/swlshiv-banchi/9083f38a-e106-4ce8-bfe0-0e97fb1fe753) and me. If a point is false, say so with what you read.
