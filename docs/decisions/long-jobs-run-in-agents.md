---
id: pending
slug: long-jobs-run-in-agents
---

# The triage holder's long jobs run in agents

## The ruling

Kind: build
Plan: docs/decisions/long-jobs-run-in-agents.md#the-ruling (all)
Home: hooks/guard_stream.py

Ruling `own-record-writes-and-long-jobs-leave-triage`, owner, 2026-12-31 02:13 CST, typed: "Start those two". A guard refuses the lease holder's main-session background calls, so long jobs run in agents.

- Guard rule `triage-bg-job` (`hooks/guard_stream.py`, `triage_bg_hit`) refuses a Bash or PowerShell call with `run_in_background`, made by the main loop of a session that holds `lease/triage`.
- It passes: one lone `mail wait` call, an agent's call, a foreground call, the terminal tool, a session with no lease, and a lease that cannot be read (it fails open).
- The route for each refused job is one agent that runs it in its own foreground. A longer job than one foreground call takes, the agent runs with its own `run_in_background`. A short merge tool call, its ready mark or its confirm, runs in the main session's foreground.
- A PR that changes rules or records goes to a lane.
- A session that takes the lease for one write is refused only until it gives the lease back.
- Mistake: the main session of triage ran long jobs itself. Harm: 75 merge calls and 17.6M tokens read again in that session (the delegation lane's measure, step `long-jobs-run-in-agents`).

## Limits

- An agent cannot set a check-in (`REMOTE_OUTWARD_TOOLS` in `hooks/shared_names.py`, read in the code). The holder sets it.
- One foreground call stops at 10 minutes (the Bash tool's own stated limit, not measured).
- Whether an agent's merge passes auto mode in a cloud session is unmeasured. The foreground merge in the main session stays open.
- Whether an agent stays alive until its own background job ends is unmeasured.
- A foreground merge is not refused. How many of the 75 calls ran in the background is unmeasured, so the saving is unmeasured.
- Not seen by the rule: a Monitor call, a foreground `cmd & echo $!`, and a foreground call that its timeout moves to the background.

## Cost

No new process: `guard.py` already runs on each shell call. A background call that is no lone `mail wait` adds two local git reads (checkout top, tracking ref). Only a session that the tracking ref names as holder reads origin, at most 4 more git starts. No file is written. The case `triage-bg-job: the cost` in `tests/guard/s44600-lease-background-job.py` proves that a non-holder reads no network.
