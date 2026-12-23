# Plan: a new agent waits its turn at a Full Mac

Owner, typed, 15:25 CST Dec 23 2026: "i'd be pretty open to this if it can be run lightly and well, so go plan it out". Page item 1315. He added at 15:46 CST: "first probe/plan/test first once u have something fully fleshed off come back to me for sign off". Status: probed and prototyped, not built. It waits on his sign-off (page item 1319).

Refuter: refuter opus, 2026-12-23, REVISE twice; first, the wait command wakes falsely and costs a hidden watcher, so the board waits; second, one mark, one question, no promise without the mark; all taken in, and this last version not read again (run a9f10a9dc2feee67a)

**Goal.** At a Full Mac, far fewer agents start only to be stopped, and held work starts again by itself when the load drops.

## Today, on main c2b49760387

- Full memory or a full disk refuses every Agent, Task and Workflow start (`load_hit`, `hooks/guard_load_brake.py`). CPU Busy refuses a Workflow and an explicit background start. CPU Full lets an Agent call that leaves `run_in_background` out pass, which is most desktop calls.
- `running_agent_hit` then stops that agent. Since Dec 22, 53 of 137 stopped agents were stopped on their first shell or file call (`~/.claude/guard.log` and the agent transcripts, 15:12 CST Dec 23 2026).
- Nothing starts the work again. Sessions set check-ins and read `uptime` by hand.

## The design

1. **Hold the start.** `load_hit` also refuses an Agent or Task start at CPU Full, in every form. These pass as on main: `start_session` and `start_lane`, the owed compaction audit, and the read-only roles Explore, Plan and refuter, because reading works at Full. The owner's `override load-brake` lifts the hold.
2. **Mark the held call.** The session board (`mods/session-board`) runs inside each session. When a start is refused by the brake, or a running agent is stopped at Full, it stores one mark: the call's tool, its background flag and its role. It reads this in `tool.check`, where a hook's refusal carries `hook: PreToolUse` and the reason. It never matches words in a command's output, because a log that quotes the brake would set a false mark (seen in the probe). No other refusal of rule `load-brake` sets a mark, such as a bare build outside the compile queue.
3. **Promise a wake only after the mark is stored.** The guard's own text stays "wait, then retry". The board adds "this session is woken when the load drops". So a session without the board is never told that it will be woken.
4. **Ask the same question again.** While a mark exists, and only then, every second 30 s beat asks `load_hit` about that same call. "Clear" means that this call would pass now. So the limits have no second copy, and a disk, memory or Busy refusal cannot cause a wake that is refused again.
5. **Wake one session at a time.** On clear, the board sends its session one prompt: start the held agents, and resume the ones the brake stopped. Then it drops the mark. A wake time in the shared store keeps two wakes 60 s apart.
6. **Respect a stop.** No wake goes out over the usage brake's wind-down line, or in a session under a safe stop.
7. **Fail out loud.** The mark is in the store, so it outlives an app restart. When ten checks in a row cannot be read, the board says so to the session, and drops the mark.

## Cost

| part | cost | good looks like |
|---|---|---|
| each start | no added read: a start already reads the load once | no added read |
| a session that holds work | one short Python start a minute, about 0.3 s of CPU, 0.5% of one core (measured in the prototype) | under 1% of a core |
| a session that holds nothing | one flag test per beat | nothing |
| long-lived processes, timers, logs | none added | none |
| a wake | one turn of the session | fewer than the check-ins by hand |

Turned down: a background wait command in each session. The stall watch wraps it with a watcher that lists all processes once a second (53 ms of CPU each, about 5% of a core), and ends it falsely after 300 s of silence.

## What the probe and the prototype showed

A throwaway mod in this lane's own desktop session, and short headless runs, 15:47 to 15:56 CST Dec 23 2026.

| question | result |
|---|---|
| Does the board see an agent stopped by the brake, in the desktop app? | yes, a real stop at Full |
| Does it see a refused agent start? | yes, in a headless run with a stand-in refusal; not yet in the desktop app |
| Can it start a process in the desktop app? | yes |
| Does its prompt wake an idle session in the desktop app? | yes |
| Do sessions share one store? | yes, 109 session rows in one file |
| Can it add the wake promise to the refusal? | yes, the model read it (headless run) |
| Does the mark outlive a reload? | yes, a mod reload; an app restart is not tested |
| The whole loop | an agent was stopped at 15:49:21 at a real Full; the prototype asked about once a minute, read clear at 15:55:42, when the load fell under Full, and its prompt woke the session at 15:56 |
| Cost of one check | 0.28 to 0.31 s of CPU, six checks, 0.5% of one core |

Not tested: two sessions waking 60 s apart, the usage brake and safe stop, and the hold itself, which is guard code.

## Order of work

1. **The hold**, in the guard. It is worth having alone.
2. **The wait and the wake**, in the board, with one live run in the desktop app for the refused start.

## Checks

Red first.

- Guard: a start at CPU Full is refused with the field left out, and passes just under Full. Each exception in step 1 passes. Busy, cloud and Windows stay as on main. The override lifts the hold.
- Board: a held start sets the mark. A bare build refused on an idle Mac sets none. A session with no mark starts no process on a beat (the cost test). Clear sends one prompt and only one. A disk that stays full sends none. A safe stop holds the wake. Two marked sessions wake 60 s apart.

## Sentences of decision `machine-load-brake` this rewrites

- CPU Full stops running agents and lanes only (22:05 CST Dec 6 2026). It would hold agent starts too.
- Agent starts stay as on main until the load is measured (item 1140 c, Dec 11 2026). It was measured on Dec 23.
- New agents are queued in every mode (item 1090 c, Dec 10 2026). Narrowed: a start that Busy lets pass still passes.
- "The one wait is `wait_for_cpu`". The board's wait is a second one, because a session must be woken and not blocked.

## Limits

- Held work starts a few minutes late, because the 5-minute load falls slowly.
- One wake can start several agents at once. If they fill the Mac, the next start is held again.
- A session on an override is not held, so one such session can still fill the Mac.
- It does not lower the load that running agents, tests and hooks make.
- A lane session's own refused write sets no mark. Page item 1312 decides that brake.
