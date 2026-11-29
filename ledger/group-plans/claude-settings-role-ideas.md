# Role definitions: best-practice ideas

Owner ask 11:56 CST 2026-11-24. Not tracked in git.

## Phase 1: blind (no repo read), Plan agent on Opus, 11:57 CST 2026-11-24
Its point: roles become hats (capability bundles in one file). Exclusive hats are leases on a git ref with an expiry. Guards check capabilities, not role names. Messages and picks go into git as files that need an ack. Every premise is unknown to it (blind).

1. Defining, storing, taking and dropping
   1. One `roles` file in the settings repo; per hat: paths and refs it may write, never-acts, model and effort, brief template, exclusive or not. Hooks, skills and CLAUDE.md read or generate from it. (standard)
   2. A hat is a capability bundle, not an identity; a session wears a set of hats, recorded in a state file keyed by session id. (judgment)
   3. A subagent gets exactly one hat at spawn and can never widen it. (standard, least privilege)
   4. One command: `hat take|drop|show`, plus `hat steal` (owner only); shipped as a slash command so the desktop app can take triage. (judgment)
   5. Exclusive hats (triage, batch runner, manager) are leases: holder, device, session, expiry about 30 minutes renewed on activity, generation number. (standard, TTL leases)
   6. Cross-device: a per-repo ref such as `refs/leases/triage`; take it by compare-and-swap push (`--force-with-lease`), atomic on the server for Mac, Windows and cloud. (CAS standard; git for it is judgment)
   7. Fencing: each roadmap write carries the lease generation; a stale holder's write is refused. (standard)
2. Minimum roles
   8. Session hats: coordinator (absorbs batch runner in small repos), triage (exclusive per repo), manager. A lane is a coordinator without triage; a one-lane repo wears all three. (judgment)
   9. Agent hats: builder, test-author, reviewer (design reviewer = reviewer with a design checklist), refuter, designer, Explore, Plan. Record-writer becomes a "Markdown only" scope flag on builder. Author and reviewer stay separate. (four-eyes standard; merges judgment)
   10. Manager belongs: holds a resource lease, serves a queue, never builds. Filing gripes is not a role; any hat may write a note. (standard, one owner per shared resource)
3. Guards
   11. Guard the act (path, ref, model) mapped from the hat table, never a hat name. (standard)
   12. Refuse only irreversible or shared-state writes (main, roadmap ref, leases); a reversible act without the hat gets an ask. (judgment)
   13. Every refusal names the hat that allows the act and the one command that takes it. (standard)
   14. Each guard has an incident, a red fixture, a near-miss green fixture and a false-alarm count; cull when false alarms cost more than the harm. (standard)
4. Models, briefs, parallel agents
   15. Cheap models fetch, strong models judge: Explore and manager Haiku or Sonnet low; builder, test-author, triage Sonnet medium; reviewer round 1 Sonnet high; Plan, refuter, designer Opus. Step up on a retry. (principle standard; table judgment)
   16. One brief template per hat: goal, files, rulings, out of scope, one done-check command, report cap. (standard)
   17. No fixed agent count: parallel when file sets do not overlap; the load brake and rate limits decide. (judgment)
5. Picks and split questions
   18. Each pick taken alone appends one line to a per-repo picks log on the roadmap ref: what, why, how to undo, undoable or not. (standard, audit log)
   19. The waiting page shows unreviewed picks as one digest with Keep and Undo each; a pick never blocks. (judgment)
   20. Each owner question records three parts: the part done now, an assumed undoable answer the session proceeds on, and a parked remainder; with options, a recommendation and the cost of waiting. (assume-and-flag standard; three parts judgment)
6. Messages between sessions
   21. A mailbox ref per hat (`refs/mail/<repo>/<hat>`); append-only message files with id, sender, recipient; send to the hat, not the session. (durable queue standard; hat addressing judgment)
   22. The receiver reads its mailbox with one fetch at turn start (a hook, no daemon). (judgment)
   23. The receiver acks by a file; an unacked message escalates to the waiting page after its TTL; ids make a resend harmless. (standard, at-least-once with dead letters)
   24. Live session sends only as a wake nudge, never for content that must arrive. (judgment)
7. Most common mistakes
   25. Welding roles to sessions as identities. (judgment)
   26. Rules in prose copied across CLAUDE.md, hooks and skills; copies drift and guards cry wolf. (judgment)
   27. Locks with no expiry or fencing, or held in a local file on one device. (standard)

## Facts gathered for phase 2 (Haiku, 11:57-12:00 CST 2026-11-24)
- Role PRs, open or draft, that a role lane must account for: 3709 (a read of the role launcher passes self-role-claim), 3270 (each Send wakes the page writer), 3617 (triage outbox), 3286 (model layout by role and lane kind), 3335 (handoff template and lane brief hold line), 3339 (spawn guard Round/Try marker), 3316 (reviewer round-1 model line), 3575 (cap-lift joins the model-cap ask), 3800 (agent reset refusal; owner option c says close), 3581 (a lane's acknowledgement is not an answer), 3674 (merge lock holder and expiry).
- Closed-unmerged role tries in the last 30 days: about 114 session-role and 67 agent/model PRs (counts are lower bounds; several searches hit a 40 cap), e.g. 3124 (page writer found by triage tag), 3084 (consultant role placement), 2953 (only the page writer watches the page), 1748 (lane brief names triage and batch runner), 3249 (hold the coordinator's own writes).
- Recent merged: 3805 (lane brief names the model), 3690 (audit start_session for role env and model cap), 3684 (Unstarted reasons name a shared file), 3521 (every session role has text and a brief template), 3797/3798 (gripe loop decision).
- Session export (slightly stale, 2026-11-15 to 11-20): an open ruling `own-consultant-builder-hat` (2026-11-15 14:10, "says yes to a builder hat"); owner: "my rulings are being read too strictly"; owner: "Send cheap agents to fetch facts (model haiku, effort xhigh, read-only)". No owner words found there on many hats, manager sessions or device sync.

## Phase 2: repo-informed, Plan agent on Opus, 12:08 CST 2026-11-24 (main 62b7cc5769)
Point: triage becomes a per-repo lock built on the merge lock code (ref `refs/heads/role-lock/triage` in each repo's origin), checked by the guard at each record-branch push; it proves roadmap and page writes only, never a merge. Ideas: 9 keep, 10 adapt, 8 drop. The git mailbox and the one question form are extended, not rebuilt. Lanes 1, 2 and 4 can run in parallel (separate hunks of guard.py; the plan's collision premise fails).

Premises it checked: roles are hats (session-tiers.md:17, holds); triage only roadmap writer by tag or role file (session-tiers.md:43-47, guard_merge.py:2471, :2697; fails against the owner's 11:16 answer, rewrite); a ref lock with holder, expiry, extend, takeover, unlock, two backends exists (merge-lock.md:9-32, merge.py:941, :988, :1077); the cloud proxy refuses a push outside refs/heads (merge.py:790) so ideas 6 and 21 fail as written; an agent carries its parent's session id (scratchpad-owner.md:10; cloud agent case unknown); the git mailbox exists, the reply is the ack, `mail wait` is the doorbell, the send_message doorbell was rejected (session-messages.md:23, :121, :187); no claude-settings page on this account (gripe-loop.md:13); lane 4's rules also live in guard_merge.py (self_role_hit :1950, self_role_child_hit :2047, record_writer_hit :2674); merge proof reads tags, role file, roster, STANDING_HOLDERS includes triage (guard_merge.py:1725); one question form and guard (question-form.md:5).

Ideas: keep 10 (manager), 11 (guard the act; merge proofs stay by tag), 13, 25-27, 2 (principle only), 14 (already a rule), 16 (already done, PR 3521). Adapt 1 (no new roles file; homes stay session-tiers, GLOSSARY.md:58-67, agent-model-cap table), 3 (one role per agent holds; only the triage lock widens an agent, under its parent's id), 4 (`merge --role-lock take|drop|show triage`; steal = `merge --unlock`), 5-6 (reuse Lock, GitLock, GhLock on refs/heads/role-lock/triage), 7 (guard reads the live holder at each push; no generation number), 18-19 (section d), 20 (`Done now:` line plus existing `Meanwhile:`), 21 (existing refs/heads/mail gets a role address kind). Drop 8 (six roles ruled; one-lane case already wears every hat), 9 (rows differ), 12 (hook verdicts never ask), 15 (clashes with agent-model-cap.md:30, :32, :60), 17 (already a rule), 22 (built), 23 (reply is the ack; timer breaks outcomes-mechanize-rules), 24 (owner rejected the doorbell).

(a) Triage lock: extends the merge lock's one home; holder fields reuse lock_message (merge.py:841) plus `agent`; holder id from CLAUDE_CODE_SESSION_ID else CLAUDE_CODE_REMOTE_SESSION_ID. Take: free or expired -> compare-and-swap; own -> renew; another live holder -> refuse naming holder and mailbox. Drop: release only its own commit; an agent that took it drops it before ending (brief line); expiry backstop; `merge --unlock` recovery. Expiry checked on read; renewed by `take` at each roadmap build or page-writer wake; no heartbeat; pick 2 h (unmeasured). The guard compares holder with the hook payload's session id, so a holder's agents pass (cloud agent env id unknown; measure). Cross-device: GhLock locally via GitHub API, GitLock in the cloud; Windows unmeasured. The lane's own handoff push stays allowed; on take the holder sets meta/page writer. Cost: one remote read per record-branch push, one push per take, renew or drop; unmeasured; a test proves the count.
(b) Manager role (for owner review): owns a shared scarce resource or a standing list outside any repo's lanes (simulators via bin/sim-lease; gripe lists). May answer by mailbox, keep its lists, start Explore agents, route findings to the triage lock holder or the consultant, write notes. Never builds, merges, takes the triage lock, writes a roadmap or page, rules, or starts lanes. Owner starts it on demand; Sonnet medium, unruled. Name care: GLOSSARY.md:62 lists "branch manager" as a Not name. Departs from session-tiers.md:8 (six roles).
(c) Guards: roadmap-one-writer (guard.py:208; guard_merge.py:2674, :2471) -> holds-the-live-lock check; lane handoff exception and override stay. self-role-claim (guard.py:201; guard_merge.py:1950, :2047) narrowed: still refuses CS_SESSION_ROLE and the launcher (merge rights), passes `merge --role-lock`. merge-role-proof, STANDING_HOLDERS, merge-confirm-repo, session_role.py:24 unchanged; the lock widens no merge right. _is_page_writer (feedback_guard.py:1471) unchanged. Lane 1 keeps agent-role-model and lane-effort-pin.
(d) AI picks: each pick taken alone is `mail send --kind inform` to the triage address; the lock holder adds it to an AI picks section with Keep and Undo, and to the record copy; never a starred option (page-never-preselects.md:5-7). Split question: add `Done now: <PR or commit>` or `Done now: none: <reason>` to the one form in hooks/question_form.py (item_hit, chat_hit); existing `Meanwhile:` for the session's own undoable pick.
(e) Messaging: one address kind `role/<owner>-<repo>/triage`; `mail send` resolves it to the lock holder; mail to an unheld lock waits and `take` prints it. No new store, ack file or doorbell.
(f) Order: lanes 1, 2, 4 parallel (separate hunks; second to merge rebases). Lane 3 splits: 3a lock, hats, page writer (start now); 3b manager role after owner review. Lane 4 splits: 4a the lock in merge.py (prior work: PRs 3674, 3709); 4b the guards. Lane 5 question form now; picks route and role address after 4a; prior work PRs 3617, 3270. Lane 6 unchanged.
Practices: test-practices P1-P5 (assert refused or allowed; red first via bin/red-run; one named cause; fake clock for expiry); merge-practices M5 (keep push output).
Its owner questions: Q1 approve the manager role as drafted (rec yes, owner-started, Sonnet medium); Q2 should the triage lock also give the standing merge role (rec no); Q3 where AI picks show in claude-settings, which has no page (rec a record-branch file written by the lock holder); Q4 batch runner as a per-repo lock later (rec not now; revisit after 4b).
Its deviations: one `git fetch origin main`; no gh calls, so open PRs not read.

## Refuter (Opus), 12:11 CST 2026-11-24: HOLDS WITH CHANGES
1. P4 fails as written: the merge lock is per merge run, not per session (pid at merge.py:846; dead-pid takeover at :900, :912 would let the next take on the host steal it; release keys on in-memory token and commits, :972-975; lock_ref hardcodes merge-lock/<b>, :797-799; LOCK_MAX_HOLD 6 h, :795). Fix: role lock writes no pid, skips pid takeover, releases by session id, each renew is a new take.
2. A 2 h expiry with no heartbeat breaks standing triage: an idle triage loses the lock and any lane may take it, the incident the rule exists for (lane commit 87a9d9c9 pushed step c203; session-tiers.md:44). Need: a roster-listed triage holds with no expiry, or `take` refuses while the roster lists a triage for the repo.
3. The self-role-claim change is not needed: self_role_hit fires only on CS_SESSION_ROLE or claude-role (guard_merge.py:1955-1957); role_call_of matches only exact --role (:1768-1771). `merge --role-lock` already passes. Keep self-role-claim as is.
4. A prior owner ruling is missing: debt `local-triage-tier-proof`, owner pick b on 2026-11-05 — the tier comes from a tier file only the computer's setup writes, which Claude cannot write. The lock is Claude-written; the 11:16 answer overrides that pick for roadmap and page writes only; cite it and rewrite or retire the debt.
5. P6 holds (agent carries parent's session id); unknown whether the cloud hook payload session_id equals CLAUDE_CODE_SESSION_ID; CLAUDE_CODE_REMOTE_SESSION_ID is cse_<x>, read as session_<x> (owner-override.md:76, session-messages.md:167-168) — map it the same way.
6. P5, P7, P10, P11, P9 hold; lane collisions unknown (hunks not diffed); mail held on no platform (HELD_PLATFORMS = (), hooks/mail.py:37).
Gaps: an unreadable lock (offline, rate limit) inside a PreToolUse hook — name it: fail closed, override lifts, a test proves the cost; GitLock.read runs git fetch into the checkout (merge.py ~999). Agent drop is only a brief line; the parent can drop (held by session); expiry backstop. _is_page_writer passes an unidentified writer (feedback_guard.py:1471-1482); whether a subagent's hook reads the parent's transcript is unknown; measure with the P6 cloud push.
Simpler route: keep tag and role-file proofs for a standing triage session; add the lock only as a third proof, for a session with no triage tag; refuse a take while the roster lists a triage session for the repo. Gains: no expiry risk, no cloud proof rewrite, no self-role-claim change. Gives up: one proof form; the guard reads two sources.
Owner question it adds: does the 11:16 answer override the 2026-11-05 pick b for roadmap writes? Rec: yes for roadmap and page writes only; the tier file stays the only proof of a local merge right.


## Resource-manager ideation (Opus Plan 15:25 CST 2026-11-24)

The resource-manager can be a thin session. A tool already grants the simulators, and it records each grant in a file. So the manager never grants a lease: it reads the lease state, explains it, and settles disputes. Nothing is lost when it compacts or dies. Evidence: `docs/decisions/sim-lease-tool.md:5` says the tool replaces the "Mac sim gatekeeper session" and that this session "need not stay awake". Cites are claude-settings origin/main fdbf2ce1a1 unless a file is named.

**Premises**
- P1 [ruling] Name resource-manager, one per machine, owns every shared resource there, gripes move out. Source: owner 2026-11-24, role-definitions-plan.md:56. Holds for simulators. Unknown for remote kinds (see Input Needed).
- P2 [ruling] Roles are hats. Source: session-tiers.md:17. Holds. Departs from: session-tiers.md:8 lists six roles; this adds a seventh.
- P3 [read] The grant is the lease file, not a session. Source: sim-lease-tool.md:5, :11-12; ~/.claude/bin/sim-lease:23-29. Holds.
- P4 [read] Messages go through the git mailbox only; the send_message doorbell was rejected. Source: session-messages.md:22-23. Holds. A machine-wide address does not exist yet: local addresses are only `pc/<host>/<owner>-<repo>[/<session>]` (hooks/mail.py:281-291). Fails for "one place to ask" until built.
- P5 [ruling] It compacts more often. Source: the brief only. NO HOME YET.
- P6 [read] No manager model row exists; a separate session runs the main model unless the owner names one. Source: agent-model-cap.md:62. "Sonnet medium" is only a draft (role-definitions-plan.md:47).

**Recommended minimal version**
The tools stay the enforcement. The manager is a session the owner starts on demand, on one machine. It has three duties: answer "who holds what, why am I waiting", re-order or lift a lease on the owner's word, and report load and disk when asked. It runs no timer and keeps no list of its own.

**1. Owns, grants, refuses, never**
- Owns: each machine-scoped resource kind's state view and its queue policy, today `sim-lease` (sim-lease:1-24).
- Grants: nothing itself. `sim-lease take` grants, using strict first-come order and load bars (sim-lease:18-21).
- Refuses: queue jumps without the owner's word. The guard already refuses a boot outside a lease (sim-lease:34-35; sweep-shuts-down-idle-simulators.md:16).
- Never: builds, merges, takes a triage lock, writes a roadmap or the page, rules, or starts lanes (role-ideas.md:57, carried over). It may start read-only Explore agents.

**2. Asking and recovery**
- A session asks by running the lease tool; the take itself is the request (sim-lease:9-12). Only a dispute goes to the manager, by mailbox, never SendMessage (session-messages.md:22-23).
- This needs one new address kind, such as `pc/<host>/resource-manager`, alongside the planned triage role address (role-definitions-plan.md:49). Unbuilt.
- The grant survives compaction or death because it lives in `leases.json` under a file lock (sim-lease-tool.md:12). A dead holder is dropped by pid and start time (:11).
- The owner can lift any lease: `give` works for any pid and always succeeds (sim-lease:15). This meets the 15:14 ruling (role-definitions-plan.md:58) with no manager alive.

**3. A new resource kind must declare**
- Scope: machine or remote.
- Lease tool verbs: take, give, status, with sim-lease's exit codes.
- State home: a local file with a lock, or for remote kinds a ref lease like the merge lock (merge-lock.md:9, :28-29).
- Queue order: first-come by default.
- Reaping: dead pid and start time.
- Limits, such as load bars.
- A no-op on CI.
- An idle rule run by the machine sweep (sweep-shuts-down-idle-simulators.md:5-15).
- A guard that refuses a bypass, with its incident.
- A cost line (sim-lease-tool.md:14).
- One home: extend `sim-lease` into a general `lease <kind>`, not a second tool (rule building-one-home-per-capability).
- Never write "branch manager": it is a Not name for the batch runner (GLOSSARY.md:62).

**4. Load and disk, on demand only**
It reads only when asked. It starts no poller, and `mail wait` stays the one approved waiter (session-messages.md:52). Its sources:
- `sim-lease status` for load (sim-lease:16).
- The guard's reading of memory and disk (machine-load-brake.md:7-9).
- `guard_log_report.py --rule load-brake` for brake refusals.
- The sweep's free-disk line (janitor/sweep.py:3779-3782).
- The app's storage-usage tool (`get_storage_usage`).

**5. Start, model, two machines**
- The owner starts it. No coordinator starts it, like the consultant (session-tiers.md:13).
- Model: propose Sonnet at medium effort, as a new row in agent-model-cap.md, beside the lane row (:63).
- Two machines: the simulator state is per machine (sim-lease:29) and so is the mail address (mail.py:291), so two managers never clash.
- Departs from: session-tiers.md:36-37 and :253, where coordinators talk to each other to share a simulator; the manager replaces that.

**6. Parts that need no session**
- Granting, queuing, reaping and the owner lift: the lease tool.
- Refusing a bypass: the guard.
- Stopping idle resources: the sweep.
- Refusing at a full machine: the load brake.
- Brake history: guard_log_report.

Only explaining, settling disputes and adding a new kind need judgment.

**Input Needed**
- Does "one per machine" cover remote resources such as database branches, which both machines reach? A local lease file cannot fence those. My recommendation: each kind declares its scope; remote kinds use an origin ref lease that either machine's manager can read.
- Home for "compacts more often" (P5) and for the model row.
- Wording on main is out of date: sim-lease-tool.md:5 says "gatekeeper", which is a Not name for triage (GLOSSARY.md:59).

**Deviations**
I read records beyond the brief: machine-load-brake, sim-lease-tool, sweep-shuts-down-idle-simulators, merge-lock, premise-format, GLOSSARY.md, and hooks/mail.py:281-291. The live GLOSSARY.md read is on fdbf2ce1a1, the same as origin/main. Test and merge practices apply only if a lease build follows: test-practices P2 (red first), P5 (fake clock) and merge-practices M5 (keep lock push output).

Files: /Users/shivinate/Developer/claude-settings-role-ideas.md, /Users/shivinate/Developer/claude-settings-role-definitions-plan.md, /Users/shivinate/.claude/bin/sim-lease

## Refuter on the resource-manager plan (15:27 CST 2026-11-24)

HOLDS WITH CHANGES (in the brief's terms, `revise`). The plan answers all six questions, but two of its acts have no mechanism, and a simpler route removes most of the session's duties. Neither file holds extra parts: the brief file has only the task, and the plan file has only the plan. All cites were read on claude-settings origin/main fdbf2ce1a1.

**Premises**
- P1, one per machine: holds (`/Users/shivinate/Developer/claude-settings-role-definitions-plan.md:56`).
- P2, roles are hats: holds (session-tiers.md:17). Its note that session-tiers.md:8 lists six roles is also true.
- P3, the grant is the lease file: holds (sim-lease-tool.md:12, `~/.claude/bin/sim-lease:29`).
- P4, mailbox only: holds (session-messages.md:22-23). The repo-only addresses are confirmed at hooks/mail.py:288-292.
- P5, compacts more often: no home, as the plan says.
- P6, no model row for the manager: holds (agent-model-cap.md:62-63).

**Changes**
1. "Re-order a lease on the owner's word" has no mechanism. sim-lease has only three verbs, take, give and status (sim-lease:5-7), and its queue is strict first-come (:21). A re-order would mean editing leases.json by hand. Drop the re-order, or name a new verb as a build.
2. "Give meets the 15:14 ruling" overreaches. That ruling is about the triage lock and asks for a typed override or a page button (role-definitions-plan.md:58). `give --pid` (sim-lease:14, not :15) frees the lease only. The holder's simulator stays booted.
3. Remote kinds, such as database branches: the plan says to use "a ref lease like the merge lock". The merge lock takes over on a dead pid on the same host (merge-lock.md:22-23). The earlier refuter found that unfit for a lock a session holds (role-ideas.md:66). The right base is the triage role lock: no pid, released by session id (role-ideas.md (a), role-definitions-plan.md:44). That lock lives in merge.py. So "extend sim-lease into `lease <kind>`" gives two homes, not one. Name the split, or pick merge.py's lock for every kind.
4. The brake-history command is wrong as written. `guard_log_report.py --rule` works only with `--between` or `--outcomes` (lint/guard_log_report.py:19, :247).
5. Several cites point at the wrong line:
   - sim-lease:16 is :15.
   - sim-lease:34-35 is the guard allowing a launch the session holds a lease for. The refusal is at sim-lease-tool.md:20.
   - sweep-shuts-down-idle-simulators.md:16 is the 2-device boot cap, not a lease check.

**Simpler route**
- Make the "one view of load and disk" a command, not a session duty. `read_load()` already exists (hooks/guard.py:5470).
- Extend `sim-lease status` to print memory, free disk and the brake-refusal count. The plan's five sources become one bounded read, with no session.
- Then the manager has almost nothing left. Explaining becomes the status output. Disputes need the owner's word anyway, so they can go to the owner's page. Adding a new kind is lane work.
- The role becomes a hat that any session the owner starts wears on demand. The `pc/<host>/resource-manager` mailbox address is not needed.
- What it gives up: a standing place for sessions to send disputes, and a session that can explain a wait in words.

**Gaps**
- Nothing records an owner-ordered queue jump, so it would not survive the manager's compaction (ties to change 1).
- The plan needs no act the task does not ask for.

No Monitor or background tasks were started.


## Stale holds, blind Opus design (17:56 CST 2026-11-24)

**Pick: typed holds, checked live where they already get read (design A).** I read no repo or files, as the brief asked. I checked premises only against the global CLAUDE.md already in context. I did not check `GLOSSARY.md` or the `test-practices` and `merge-practices` decisions, so the names "hold" and "end condition" are unverified.

**Premises**
- P1. A hold outlived the owner's lift by 24 minutes. Source: the brief (incident). Unknown.
- P2. The text check gave 70% false alarms on 53 hits. Source: the brief. Unknown.
- P3. No watcher or timer unless it costs less than it saves. Source: rule `outcomes-mechanize-rules` (turn rules into checks). Holds.
- P4. The owner prefers mechanisms over written rules. Source: the same rule. Holds.
- P5. A watcher already wakes a session on CI red or green. Source: rule `git-ci-wait-checks-in`, which names `hooks/ci_wake.py`. Holds as written; the code is unknown.

Simpler route the facts open: the 70% false-alarm rate came from guessing meaning from prose. A hold that is typed when written needs no guessing, so it raises no alarm.

**A. Typed holds, checked live.**
- How it works: a hold is one line, `hold <act> until <kind> <arg>`. The kinds are a closed set: `pr-merged N`, `main-green`, `owner-item <id>`, `file-free <path>`. A hook refuses a free-text hold. Two reads that already happen check each hold: loading a handoff, and the merge tool. A hold whose condition is true is dropped, with one line, for example "PR 12 merged 14:03".
- Cost: one REST read per hold per load or merge. No new process.
- How it fails: a cause outside the closed set. It falls back to `owner-item`, which the owner's answer on the waiting page clears.
- False alarms: none. It never guesses. It only reports a true condition.

**B. The hold lives only at the gate.**
- How it works: handoffs may not state holds. Holds live in one file per repo. The guard or merge tool reads that file only when a session tries the blocked act. A reader cannot obey a hold it never sees, so sessions try the act and the gate decides from live state.
- Cost: zero until the act is tried.
- How it fails: sessions are surprised by a refusal mid-merge. A session that wrongly retries just gets refused again, which is cheap.
- False alarms: the gate refuses only when the condition is live and false, never on stale text.

**C. Holds expire on read.**
- How it works: each hold carries an expiry, the expected event time plus some slack. A read past expiry shows "expired: renew with fresh evidence or it drops". The renew command runs the check itself, so it cannot be renewed by rote.
- Cost: one read. Expiry is checked lazily, so no timer is needed.
- How it fails: a real owner freeze lapses. Owner freezes therefore stay outside this design (see D).
- False alarms: the expired line is a state, not an alarm. Its risk is the reverse error, a hold dropped too early.

**D. Owner freezes as one flag.**
- How it works: "no merges until X" is an owner ruling. It lives as one flag in the merge tool's config, which only the owner's answer toggles. Handoffs cite the flag's id and never copy its text. Lifting the flag ends it everywhere at once.
- Cost: one config read per merge.
- How it fails: it covers owner freezes only, not PR waits.
- False alarms: none, because it is state, not inference.

**E. Idle-with-queue check at turn end.**
- How it works: a Stop hook fires only when three things are true: zero lanes running, at least one queued item, and a hold that names no exact blocked step or whose condition already ended. It prints the items that could run now. This targets the 20 idle minutes.
- Cost: one read per turn end.
- How it fails: it depends on A's types to judge whether a condition has ended.
- False alarms: it stays silent when every hold is live and scoped to one step.

**Why A**
1. It removes the cause of the 70% (guessing meaning from prose) instead of tuning a text matcher.
2. It runs only on reads that already happen: handoff load and the merge tool. The existing CI watcher (P5) can wake a session on `pr-merged` or `main-green`, so it adds no process.
3. D becomes A's `owner-item` kind. E becomes cheap once holds are typed, so either can follow later without rework.

Risk: the closed set of kinds may be too narrow. Count the free-text holds the hook refuses before adding a kind. That count was not measured.


## Refuter on the stale-holds design (17:58 CST 2026-11-24)

HOLDS WITH CHANGES (revise). Design A is partly built already, one premise fails, and a hidden premise brings back the 70% false alarms.

Extra parts, set aside: your message added a reading list (pr-ledger, ci_wake, PR #3335) and a goal ("find what already exists"). I used them only as places to look.

**Premises**
- P1, the hold outlived the lift by 24 minutes: holds as recorded. Roadmap step `hold-names-its-end` says the lift was at 20:41 CST and the hold ended at 21:05 CST. It also marks this "coordinator's account, unchecked".
- P2, 70% false alarms on 53 hits: holds as recorded, in the body of PR #3335 (the docs-only "Ends:" lane, still open).
- P3 and P4: hold, from the global rule.
- P5 fails for the use A puts it to. `hooks/ci_wake.py:2-5` starts a watch only on `gh pr ready` or a ready MCP call, and watches that PR's own CI. Nothing wakes a session when another PR merges or main turns green.
- Hidden premise: "a hook refuses a free-text hold". This fails. To refuse a hold written in prose, the hook must first spot it in prose. That is the same detector that gave the 70% (#3335).
- Hidden premise: typed holds do not exist yet. This fails.
  - `merge/merge.py:6910-6913` already types PR holds: label `held`, `parked` or `replaced`, plus a `Waits on: debt:<slug>|page:<id>` line. A label with no valid line shows red (decision `pr-ledger`).
  - The handoff names owner waits by page item number only (`hooks/precompact_handoff_prompt.md:53-59`).
  - `skills/roadmap/build.py:1689-1720` lists steps that wait on a closed, unmerged PR.
  - At handoff load, `hooks/precompact_handoff.py:795-811` (`premise_note`) already tells the session to recheck every premise that is not a ruling.

**Simpler route:** extend the one home that exists, `PR_WAITS_LINE` and `pr_waits_item` in `merge/merge.py`.
- First, show a `Waits on:` hold as "ended" when its page item is closed or its debt is gone. Today `pr_waits_item` (`merge.py:6922`) never checks this. Roadmap step `hold-cites-live-item` (a todo) asks for exactly this.
- Then add `pr:N` and `main-green` kinds to the same line.
- Let the handoff reread at load judge hold lines written in that form.
- No refusal hook and no new kind list. What it gives up: holds written in plain prose stay unchecked.

**Gaps**
- A does not touch the 20 idle minutes. A `file-free` kind prints no work that could run now. Design E, or the planned `Unstarted:` check in `lint/report_guard.py` (pr-ledger part 4), does.
- The incident hold ("until the plan") was lifted in owner chat. It fits no kind in A, so it falls back to `owner-item`. That only clears if someone closes the page item. Whether that freeze was a page item: unknown.
- The plan does not say what happens to open PR #3335, step `hold-names-its-end` (status doing), or step `hold-names-its-ruling`.
- A has no test showing the check goes red on the defect, as `verification-trust-guard-after-red` requires.

Nothing changed: no Monitor or background task was started.

Build it, in the smallest form: add the item-open and debt-exists check to `Waits on:` in `merge/merge.py` (step `hold-cites-live-item`), then add `pr:N` and `main-green`, with no refusal hook on prose.


## Resource-manager and gripes home, blind Opus with web (20:46 CST 2026-11-24)

**Recommendation:** the lease tool alone does all lease work. A resource-manager session holds no authority, so everything works the same when none is running (acceptance test). Gripes move into the settings repo's store as debt or note files. The holder of `lease/triage` for settings writes them. The builder's fix PR deletes each one.

**Premises** (source kind in brackets; blind brief, so decisions, debts, GLOSSARY and code are unread)
- One lease concept, stored in git, words take, give back, lift [owner ruling 1]: holds by brief.
- Owner can lift any lease, dead holder included [owner ruling 2]: holds by brief.
- A manager runs only where the owner starts one [owner ruling 3]: holds by brief.
- Findings are debt or note files [owner ruling 4]: holds by brief.
- Mac, Windows and cloud can all push `refs/lease/*` to one shared origin [design assumption]: **unknown**. Cloud may refuse refs outside branches. If so, the store choice falls; the fallback is `lease/*` branches.
- The words in this plan match GLOSSARY.md [global rule]: **unknown** (blind). "Generation" is a new word here and is unchecked.

**Lease tool (design, so the manager list below reads in context)**
- Store: one family of refs on the shared origin, e.g. `refs/lease/<repo>/merge-main`, `refs/lease/mac/duo-1`. Each ref is a commit holding holder, machine, task, taken-at, expires-at and a generation number.
- I reject one machine-local store per machine. It is git in name only: the owner could not lift those leases from elsewhere (ruling 2), and cloud cannot reach them. Push delay for CPU-slot leases is unmeasured. Measure it before designing around it.
- Every take, give back and handover is one compare-and-swap: `git push --force-with-lease=<ref>:<observed-sha>`. A first take uses an empty expect value, which means the ref must not exist (web: git-push docs). A plain fast-forward push would silently overwrite a live lease, so the tool never uses one.
- `--atomic` gives all-or-nothing when taking several refs at once (web: git-push docs). The docs mark expect-value forms experimental, so pin the git version and test it.
- Expiry: anyone may take a lease whose expires-at has passed. This mirrors renewTime plus leaseDurationSeconds in Kubernetes Leases (web: K8s Lease docs).
- Heartbeat renewal is rejected. It needs a background loop in every holder, and the global rules forbid a new long-lived process or timer. Instead, size the TTL to the task, add an explicit `extend`, and let long commands (build, simulator boot) extend from inside themselves.
- Lift: an unconditional ref delete that never parses the record, so a corrupt lease is still liftable. It matches LFS `unlock --force` and Jenkins "steal" (web: Git LFS man page, Jenkins plugin). The plain git one-liner is documented, so a lift works even when the tool itself is broken.
- Fencing: the generation number is the fencing token (web: Kleppmann). Merge-main is fenced by the PR head SHA. Triage writes are fenced by compare-and-swap on the record branch. Simulators cannot be fenced, so their holder re-reads the lease before each install or reset. That remaining risk becomes a debt.
- Waiters retry with backoff. A queue of wait refs is deferred: it needs its own expiry and its own reaper.

**A. Manager duties, only where the owner starts one**
- Does only work no requester triggers: reset a dirty simulator, delete an orphan database branch, and prune disk, but only after a lease has expired or been lifted. It takes the lease itself to do the cleanup.
- Renders "who holds what" when the owner asks, on demand. Any watching on a schedule needs a cost record first.
- Files a debt or note for each lease-tool defect it sees.
- May message a holder only when that holder's work must change, such as "your lease was lifted". Owner questions go to the questions page, never to chat.
- Never grants, extends, gives back or lifts another session's live lease (lifts belong to the owner), takes a lease for someone else, keeps any state outside git, or polls per tool call.
- Without a manager, the next taker does the cleanup at take time, at its own cost.

**B. Gripes flow**
- Home: GitHub issues fail ruling 4. Issues used only as an intake step create a second home and break one-home-per-capability. A list kept by a manager is the thing that went stale.
- Each gripe is one file in the settings store: a debt record if it is likely to bite in normal work, otherwise `docs/notes/<slug>.md` with a slug of 32 characters or fewer. No numbered id is claimed on a branch. The old notes file takes deletes only.
- Writer: the session holding settings `lease/triage`. It dedupes against the store when it writes, gives each debt a tier, and groups debts into roadmap steps.
- To the builder: the coordinator starts one lane per roadmap step. The fix PR deletes the debt file in the same commit. A note becomes a debt only after a real incident.
- Migration: the manager hands its ~150 items to the triage holder once. The migration report names every item dropped or merged as a duplicate. Then the list is deleted.

**C. Failure modes and what catches each**
1. Holder dies holding a lease: expiry lets the next taker in, and the owner can lift at once.
2. A paused holder writes after expiry: the fencing token catches merge and triage writes. Simulators get a re-read before each step, and the remaining risk is a debt.
3. Two takes race: compare-and-swap lets one push win. A test runs two concurrent takes and expects exactly one winner.
4. Clocks differ across Mac, Windows and cloud: TTLs carry a margin of minutes, and the tool refuses a take when the local clock disagrees with the server's HTTP Date header. Unmeasured.
5. Origin is unreachable: the read is UNKNOWN and the take is refused. The lift needs only plain git.
6. The lease tool has a bug that breaks every repo: the plain-git lift is the recovery, and it does not depend on the tool.
7. Starvation under backoff: the tool counts failed takes per waiter, and the on-demand view shows waiters past N. Wait refs are added only if this happens.
8. A holder forgets to give back: expiry catches it, and the view lists leases near their limit.
9. The triage holder dies mid-intake: its lease expires, and the gripe is still in the reporting session's report.
10. A debt goes stale: the fix PR deletes it, and a lint flags any debt whose named check already passes.
11. A duplicate gripe: triage dedupes at write time against store titles.

**Input Needed**
- Sessions in other repos writing gripes into settings is cross-repo work. It needs your standing grant, or gripes travel by report to the settings triage holder. I have not chosen.
- Whether cloud may push `refs/lease/*`: unknown, and it decides the store.

**Sources (web)**
- [Kubernetes Leases](https://kubernetes.io/docs/concepts/architecture/leases/)
- [git push docs](https://git-scm.com/docs/git-push)
- [git lfs unlock](https://man.archlinux.org/man/git-lfs-unlock.1.en)
- [Jenkins Lockable Resources](https://plugins.jenkins.io/lockable-resources)
- [Kleppmann, How to do distributed locking](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html)
- [GitLab issue triage](https://handbook.gitlab.com/handbook/product-development/how-we-work/issue-triage/)


## Refuter on the blind resource-manager plan (20:48 CST 2026-11-24)

HOLDS WITH CHANGES (revise)

Extra parts in the brief: the "Check at least" paragraph and the custom verdict line are the orchestrator's additions, not the planner's brief. I checked their points against the repo, but I judged the plan without them.

**Premises:**
- **Cloud can push `refs/lease/*` (plan says unknown): fails.** The cloud proxy refuses any push outside `refs/heads` (merge/merge.py:813) and refuses ref deletes (merge/merge.py:284). The store must be branches, `refs/heads/lease/*`, as the merge lock already is (merge/merge.py:822).
- **"Lift is an unconditional ref delete, a plain-git one-liner": fails in cloud** for the same reason (merge/merge.py:284). Main releases a lock by force-pushing a commit marked `expires: 0` instead (`GitLock.released`/`unlock`, merge/merge.py:1069-1095). Lift should work the same way, and that push must not parse the old record.
- **The lease tool is a new design: weakened.** `GitLock` already does compare-and-swap by `--force-with-lease` with an empty expect value for a first take (merge/merge.py:1040-1042). It also has expiry, `extend_for` with a 6 h bound (merge/merge.py:974-992), release, and unlock. So the tool is a generalisation of `GitLock`. `GhLock` (the GitHub-API lock used off cloud) has no compare-and-swap, which is two filed debts (docs/decisions/merge-lock.md, "Known gaps"). Putting every machine on `GitLock` retires both.
- **"Expiry is how a dead holder is freed": weakened.** The merge lock already takes over at once when the holder's pid is gone on the same host and boot (`holder_state`, merge/merge.py:923). `bin/sim-lease` reaps dead or reused pids with no timer (docs/decisions/sim-lease-tool.md, ruling 5). The plan drops both and leaves expiry alone.
- **Simulator leases move to git: holds under ruling 1, but the plan never says so.** Today `bin/sim-lease` keeps a machine-local `leases.json` (sim-lease-tool.md, ruling 6) with a strict first-come queue and load bars (rulings 2-3). A guard reads that file through `live_leases`. The plan defers wait refs, so it drops the queue that already prevents its failure mode 7 (starvation).
- **TTL plus extend for `lease/triage`: clashes with how triage works today.** The triage right comes from the roster role proof, with no expiry (hooks/guard_merge.py:2471, 2697). A standing triage session that is idle and cannot heartbeat would lose its lease. I found no record of the owner's "held while live on the roster, no timer" idea on main, so that ruling is unknown.
- **The debt/notes store exists: holds.** It is docs/debts (225 files, README rules), docs/notes (1050 files) and rule `roles-findings-are-debts-or-notes`. It already has sightings counts (`Seen: YYYY-MM-DD xN`), a builder pick (`check_record_slugs.py --next-debt`), and a Retire test run at close (docs/debts/README.md:22, 30; lint/check_debt_retire.py).

**Simpler route:**
- **Leases:** extend `GitLock` into `lease <name> take|give|extend|lift` on `refs/heads/lease/*`. Keep pid reaping and the queue from `sim-lease`. Drop the generation number (the compare-and-swap sha already fences), the HTTP-Date clock check (a new check with no incident), and the lint for debts whose check passes (Retire already runs at close). This loses nothing the plan measured.
- **Gripes:** any session files a debt or note in its own PR, as the rule already allows. A repeat bumps `Seen xN` instead of adding a file. The builder takes `--next-debt` or the triage roadmap steps. Making the triage holder the only writer adds a role that no ruling asks for. What this gives up is grouping at intake.

**Gaps:**
- Omitted: migrate `bin/sim-lease`, its guard read and `bin/sim-test` onto the git lease.
- Omitted: retire `GhLock` and its two debts.
- Omitted: a no-expiry form for `lease/triage`, freed by give back, roster removal or owner lift. `expiry_of` already reads a missing expiry as never expiring (merge/merge.py:879-880).
- Omitted: a cost line for each lease poll. A waiting `sim-lease` take polls every 2 s, and on git each poll becomes a network read.
- Not needed: the generation number, the clock check, and the lint in failure mode 10.

Files: /private/tmp/claude-501/-Users-shivinate--claude-spares-spare-hyWua4/9cabc97c-9f40-430d-818d-961a2e4837a3/scratchpad/rm-plan.md (the plan), and a read-only copy of main's merge.py at /private/tmp/claude-501/-Users-shivinate--claude-spares-spare-hyWua4/9cabc97c-9f40-430d-818d-961a2e4837a3/scratchpad/merge.py.
