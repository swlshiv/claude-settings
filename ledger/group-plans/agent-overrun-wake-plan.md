# TASK BRIEF (word for word, the step record and my feed)

Step record (origin/roadmap:roadmap/data/steps/agent-overrun-wake.json, saved beside this file as agent-overrun-wake-step.json):
title: "a spawner gets one wake when an agent runs past a measured time for its role, and the ready step refuses with a reason"
why: "a spawner gets one wake when an agent runs past a measured time for its role, and the ready step refuses with a reason while the session's own heavy jobs run (OFCI coordinator gripe 14:07 CST Dec 3 on the owner's word \"im convinced they're not being ran effectively\": two..."
note: "Ported once from the open-work sheet. Lane: Machine lane. State: queued, rank by relief. PR none."

My feed to the machine lane (11:09 CST Dec 6): "First search main for an existing home: the stall-watch hook, ci_wake, and any agent-age reader. It may be partly built, as the last step was. Governing rule: outcomes-mechanize-rules (watching must cost less than what it watches). So the wake reads on demand inside a process already running, starts no long-lived process or timer, and its record states and tests its cost. The overrun times come only from measured role times; name the samples. Send me a short plan before you build, and I will put it to a refuter."

# PLAN (word for word, as the machine lane returned it, 11:28 CST Dec 6)

PLAN for step:agent-overrun-wake: half 1 is partly built; I propose to build only the missing part of half 1 and NOT half 2 (ready refusal) without a ruling.
FOUND (Explore map, read-only): hooks/stall_watch.py already blocks Stop once a background agent is past one age, AGENT_LONG 1800 s (:224, stop() :2000, rows :2051, check-in remedy :1894), asking for a one-time check-in at most 30 min ahead (decision stall-watch, docs/decisions/stall-watch.md:198-210). Gaps: one age for all roles; fires only at Stop (:238); launch record has no role field. ready_pass: guard_merge.py reads no own jobs; `merge N --ready` is exempt from fg-bash-while-bg by owner ruling (docs/decisions/fg-bash-while-bg.md:12, 18:33 CST Nov 25).
BUILD (half 1): (a) capture the role (`subagent_type` of the launching Agent call) in the pass at stall_watch.py:999, keyed like job_call :993; (b) one row per role in hooks/limits.json, read in stop() :2040 in place of the single age, a missing role falls back to AGENT_LONG; (c) the check-in remedy names the role and its limit. Departs from: main one age 1800 s for every role; this makes it per role.
COST: one role lookup inside the transcript pass already running at Stop; no process, timer or file added; a test pins it (no new read) beside the red case. Red first (test author): a background builder past its row but under 1800 s blocks Stop with one check-in; red on today's code.
SAMPLES (first-to-last timestamp of subagent transcripts, started since Nov 20, all projects, 448 unreadable skipped; resumed agents inflate the max): median / p90 / p95 min, n: builder 19.7/72.5/113.8 (887); test-author 21.6/73.8/108.9 (1081); reviewer 7.1/18.2/22.6 (1134); Explore 5.0/12.2/14.9 (416); record-writer 7.0/18.5/29.5 (292); Plan 4.8/21.6/39.3 (36); refuter 3.2/6.1/8.0 (172); designer 20.5/37.7/62.5 (59). Proposed limit = p95 rounded up to 5 min: builder 115, test-author 110, reviewer 25, Explore 15, record-writer 30, Plan 40, refuter 10, designer 65; others keep 1800 s. Caveat: builders and test authors run past the 15-45 min briefs I give; p95 is a floor for "unusual", not a target.
NOT BUILT (half 2): refusing `merge N --ready` while own heavy bg jobs run reverses the owner's exemption (fg-bash-while-bg.md:12); "heavy" for bg work has no list (only a test-suite list at guard_stream.py:775); it overlaps step:cpu-queue-all-heavy-work (the sheet row says so). Question for you: which step owns it?
Sheet row full why (192e3ee261): gripe 14:07 CST Dec 3, two agents on small briefs ran over an hour with no report; a ready step hit the 3,600 s limit while a rebuild and four builders shared the PC; cause unmeasured.
Waiting for your refuter verdict and Go before any spawn. Filed: nothing.

# REFUTER (af4f5561e523df6d3, opus), 11:30 CST Dec 6: REVISE
1. Each role's limit = min(p95 rounded up, 1800 s): builder, test-author, designer, Plan stay at 1800 s; reviewer 25, Explore 15, refuter 10, record-writer 30 get lower.
2. "Fires only at Stop" gap is real and the plan leaves it: at Stop, each open background agent with no qualifying check-in blocks once and asks for one check-in at its crossing. Widens owner ruling QQ c (stall-watch.md:198): needs his word.
3. Reading rows from hooks/limits.json adds a file read per Stop: state it in the record and the cost test; rows as `outside-measured` with n and date.
4. Declining half 2 is right; owner of half 2 = step:cpu-queue-all-heavy-work; drop "and the ready step refuses with a reason" from this step's title.
5. Re-measure short roles from launch/resume to end notice, background agents only, split at resumes.

# TAKEN (the Sim Manager's pick, not an owner ruling), 11:31 CST Dec 6
Build 1, 3, 5 now. Change 2 goes to the owner as a question; not built until his word. Change 4 to Triage.
