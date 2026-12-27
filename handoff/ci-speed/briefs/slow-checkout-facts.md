# Lane `lane/slow-checkout-facts`: say what git's silence stop really ends, and how to make a slow checkout quick

Records and skill text only. Base: origin/main after a fetch. Rewrite in place, plain short sentences, no history. Cite a decision by its name.

**1. docs/decisions/hang-stop.md, the bullet "A stalled git transfer in CI ends by itself" (line 34).** It claims too much. Say what is true:
- Each workflow with an `actions/checkout` step sets the pair 1 and 600. Git ends a transfer that brings less than 1 byte a second for 600 s: a dead connection. Checkout then tries again.
- It mostly does not end a server that is stuck but still sends git's keepalive, a 5-byte packet every 5 s (git's default `uploadpack.keepAlive`), since that is 1 byte a second. Measured against a local test server, Dec 25, 2026, limit 1: of 10 fetches 3 ended on time, 5 late, 2 never.
- It does not end a slow download. banchi job 160058644856 ran with limit 1000 and time 120: one fetch took 878 s and succeeded. The cure for that is a smaller download (skill ci-hygiene, step 21).
- Not built: a higher limit. No stuck server has been proven in a real run. 2 is unsafe when keepalives arrive unevenly (9 of 10 fetches never ended in 480 s, delay up to 2 s, curl 8.5.0). 3 and 10 held, but such a number is one we set ourselves, so it is the owner's to pick (decision outsider-fixed-numbers). The built change with 10 is branch archive/lane/checkout-keepalive. Reopen it on the first checkout that outlasts 600 s with only keepalives.
- Keep what the bullet says about SILENCE_STOP in .github/scripts/pages.py, the tests that pin it, the cost, and that the owner has not approved 600 for CI.
- Remove any claim there that names runs 51734987376 or 51751245748 as proof of a stuck server, unless the text says "cause unknown".

**2. skills/ci-hygiene/SKILL.md.**
- Step 21 ("Check out the head tree only"): add at most four short sentences. When a job does not read a large folder, leave it out with a sparse checkout: `sparse-checkout-cone-mode: false`, then `/*` and `!/<folder>/`. Measured in banchi, Dec 25, 2026, 12 browser shards in one run each: median 15 s with the full download (run 51779840107), 6 s without its 290 MB demo folder (run 51780141984). Add a check that fails when a step needs a left-out folder. The files then come in a second fetch, which has no retry of its own.
- Line 115 ("so a fetch that gets no byte for 600 s ends"): keep it, and add one sentence: it ends a dead connection, never a slow download.
- Look in snippets.md and in the audit question about the silence stop (about line 536) for a claim that a stalled or stuck checkout always ends. Correct each in the fewest words.

**3. Two debts, one file each in docs/debts, in the form of the files beside them** (read two neighbours and docs/debts' own rules first; slugs of 32 characters or fewer):
- `slow-or-stuck-read`: a session called slow checkouts stuck, built a lane on it and asked the owner a question that he then did not need (Dec 25, 2026, page card 1396, withdrawn). Before a report or a question calls a CI step hung, read whether it finished, and which limit it ran under. Seen once.
- `after-merge-no-head-branch`: in a child repo a cloud lane cannot run the after-merge `merge N --confirm`. GitHub deletes the head branch at the merge, and guard rule merge-confirm-repo then finds no head branch on origin and refuses. So banchi 1351, 1352, 1353 and 1356 have no after-merge step and no pace numbers, and the CI wake still asks for it. In claude-settings the same call passes. Fix: for a pull request that REST shows merged, accept the local lane branch that holds its head commit. Seen four times, Dec 25, 2026.

**Checks:** `python3 lint/check_record_slugs.py`, `bin/cheap-lints --diff origin/main` through `~/.claude/bin/verdict`, and `python3 lint/compliance_probes.py lines . --base origin/main` (paste its lines in the report). Commit message in a file, `git commit -F`, ending with:
Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
