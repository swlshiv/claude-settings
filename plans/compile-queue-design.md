# Compile queue: design for the build (machine lane, 23:58 CST Nov 28)

Plan: group-6-plan.md A4. Refuter: q12-compile-refuter.md (its five changes bind). Read of main: the Explore audit summarized here.
Rulings: owner 14:30 CST Nov 23 "i'm fine with counting from cpus", one shared system, local and cloud may differ; owner 10:33 CST Nov 24 "Agents wait in queue" (compiles); Q12 pick (11:12 CST Nov 25): a compile take is granted when git cannot be read, compile kind only; owner 23:52 CST Nov 28 (relayed, question 21c): CPU-count default, one config value, never under 3 on this Mac, "for sure 3+ will work"; report real waits after it runs.

## Picks (marked; refuter and Sim Manager asked)
- P1 One shared home for the Mac. Compile leases live on the claude-settings remote of the tool's own checkout (the installed copy resolves to it), not on the calling repo's remote. Why: per-repo remotes give Degen and home N slots each, so the Mac gets 2N or more. Reading of "one family of branches on the repo's own remote": the family's repo is claude-settings.
- P2 Public remote: a record holds no hostname, path, user name or calling repo. Host id is a short hash of the host's hardware UUID (or hostname when that cannot be read). Holder is `run-<hosthash>-<boot>-<pid>-<start>`.
- P3 Slots: `COMPILE_SLOTS` env when a positive integer, else max(3, cpu_count // 4), never more than cpu_count. 15 CPUs give 3. One value, read where `CI_JOB_LINT_WORKERS` and `MUTATE_JOBS` are read (env), since a per-host config file is K27's job.
- P4 Cloud is never blocked: in a cloud session any unknown read or refused push grants, and logs it.

## Behaviour
- Verb: `compile-queue run [--wait SECONDS] -- CMD...` takes a slot `compile-<hosthash>-<n>` (n from 1 to slots), runs CMD, gives the slot back on every exit the process can catch (normal, error, INT, TERM, HUP), and exits with CMD's code. A dead holder's slot is taken over (below), so SIGKILL is recovered at the next take.
- Wait: all slots held by live holders: sleep and re-check, up to `--wait` (default `COMPILE_QUEUE_WAIT_S`, else 540 s, inside one 600 s foreground call). Past it: exit 1, naming each holder and its slot. Not first come, first served; say so in the record.
- Nested: a run sets `COMPILE_SLOT_HELD=<slot>` for CMD; a run that sees it set runs CMD at once, takes nothing, gives nothing back.
- Same session, two agents: the holder is per run, so each gets its own slot. No session id needed.
- Dead holder: a slot whose holder has this host's hash and boot, and whose pid is gone or has another start time, is free to take over (force-with-lease from that record's sha). Liveness reads reuse the merge tool's same-host check (merge/merge.py around 924-983, loaded as lint/_test_temp.py loads it); merge.py is not edited. Another host's holder never matches (slot names carry the host).
- Unreadable git (Q12, refuter changes 3 and 4): a failed tip, fetch, log or timeout grants at the first failed read, tries no other slot, prints one stderr line, and logs `grant=unread`. A refused push and "kept changing" still refuse (exit 2), except in a cloud session (P4).
- Disk: the take reads the brake's own disk floor (one home; cite its symbol) on every path, the unread grant included. A full disk refuses.
- Order: compile slot first, then the sim lease, so two queues never wait on each other.
- Read refs: each read uses its own `refs/lease-read/...` ref and deletes it (debt `lease-read-shared-ref`, 18 of 160 reads failed with 8 readers). Fixed in hooks/lease.py, red first; under Q12 a failed read grants over the cap.
- Log of waits: one line per run in `${CLAUDE_CONFIG_DIR:-~/.claude}/state/compile-queue.log`: time, slot, seconds waited, grant kind (taken, takeover, unread, nested, cloud), exit. Bounded to the last 2000 lines. Reader: `compile-queue waits` prints runs, runs that waited, median and longest wait; the Sim Manager reads it for the owner's slot pick.

## Where it attaches
- `bin/sim-test` (its `xcodebuild test`), `bin/ios-ship` (archive and build; export stays outside), `skills/ios-apps/templates/Makefile.tmpl` (`swift test`, `build-for-testing`). A new prefix word for agents to type is not built: it would need `COMMAND_WRAPPERS` in guard_core.py, owned by guard split.
- Coverage: Degen's `make native-check` runs `swift test` and `xcodebuild build-for-testing` directly before it calls `sim-test`, so only its sim-test part queues until Degen's Makefile uses the template targets (another repo) or a guard refuses bare compiles (a later PR, guard slot asked first).

## Records
- docs/decisions/lease.md: rewrite the Unknown reads line in place with the compile carve-out (Q12, with the refuter's limits); add the compile kind, its cost and its log; the lost-work line: compile leases last minutes and the list needs 6 hours idle, or say why the build is still safe.
- docs/decisions/machine-load-brake.md Full only: a running agent waits in the compile queue (owner 10:33 CST Nov 24), compiles only.
- skills/ios-apps/SKILL.md the one-build rule and its heading: another session's build does not block yours, the queue does.
- Cost per run, to state and pin with a test: git starts per take and per re-check, pushes per take and give, files written (the log line, read refs deleted), re-check interval.

## Not in this build
- A guard that refuses bare compiles (needs a guard slot; last, small PR).
- A per-host config file (K27).
- Load-average gates from the compile guard spec (not ruled).
