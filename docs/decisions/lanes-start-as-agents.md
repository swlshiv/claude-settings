# A lane is a session, local and cloud alike

## The ruling

Owner, 2026-11-04 07:56 CST, waiting-page item 168 (what a lane is), pick a: a lane is a session everywhere. The same team of sessions (coordinator, triage, batch runner, lanes) runs all on the owner's Mac or all in the cloud, as one concept. The owner asked (2026-11-03 22:26 CST) why an all-local run and an all-cloud run of the same sessions could not share one concept. The owner saw no reason for the cloud and the Mac to mean different things.

- **Roles, the same on local and cloud** (owner, 2026-11-10 14:23 CST, G2: "coordinator approved", "batch runner yes agreed", "lane yes agreed but solo should be able to merge ideally like it can be a one stop shop sometimes", "this collapse feels good"). Solo, one lane and lane session collapse into one role, lane. Not built: the code and guards still name the old sessions.
- **A lane is the unit of work.** It has its own branch, worktree and lane PR. A lane runs it, local and cloud alike. The GLOSSARY lane row defines it.
- **The coordinator starts each lane.** Inside a standing build the owner started, it needs no further owner grant (record `session-tiers`, A coordinator starts lanes).
- **An agent is not a lane.** A lane fans its own work out to agents, each in its own worktree (`parallelism-each-own-checkout`, each agent in its own checkout). That work is part of the lane. An agent ends with the session that started it.
- **A keep-going follow-up.** A follow-up that `parallelism-keep-going` (keep going) lets a session start with no question is an agent when it is part of the session's own topic. A follow-up on a new topic is a new lane, so it goes to the coordinator. A lane with no coordinator above it starts the follow-up as an agent and names it under Done.
- **A session starts another on the owner's words, via `start_session`.** Outside a coordinator, a session calls `start_session` only when the owner's own message, on the current turn, asked for a separate session in words. Then the kind is `user_asked`. It never uses `user_asked` for work the owner did not ask for. The one exception is the `start_lane` mod route, which labels every start `user_asked`, whatever the work (decision `start-lane-mod`, Initiation). The app refuses a `start_session` on a turn that another session's message started (the Coordinator's own call, refused 16:35 CST Dec 6, 2026). On such a turn the route is the start-lane mod (decision `start-lane-mod`): a session that loads the mod may start another through `start_lane`, if the app lets the start through. One probe got through (18:09 CST Dec 6, 2026). One call from a lane got through on a turn no owner message opened (13:43 CST Dec 20, 2026; no refusal, no card). Under Remote Control, a session that another session started cannot start a session, even on a turn the owner's message opened (19:27 CST Dec 21, 2026, no session started; controlled test 21:11-21:13 CST Dec 21, 2026). A session the owner opened can. The refusal follows the caller, not the turn, except the 19:29 CST report: a later turn started a session at 19:28 CST, and the 19:29 CST turn was refused. The 19:29 CST message was sent from the owner's computer (owner's report, 19:30 CST Dec 21, 2026), and its cause is unexplained. The 19:28 CST device is not confirmed (decision `start-lane-mod`, How it works and Evidence). A live Coordinator `start_lane` call is not measured.
- **A Mac start, until the probe answers.** The card the desktop app showed on every `start_session` call, even in Bypass, came from a guard hook that listed the tool in its PreToolUse matcher. The matcher no longer lists it (decision `start-session-not-pretooluse`). Whether a card remains after that fix is unmeasured until the owner's Bypass test. On the Mac, one session that starts another has shown the owner a card to press, and the card has dropped the lane's branch (incidents below). Until a probe answers, each Mac lane start is one press, and the lane brief makes the lane set its own branch first thing.
- **The probe.** A session on the owner's Mac measures two facts on that day's Claude version: whether the card still shows, and whether it still drops the branch. A cloud session cannot see the Mac card. The coordinator starts the probe as a lane of its own (record `session-tiers`, Who starts which session). Its result rewrites the bullet above.

Why: one name, one meaning. Two meanings of "lane" made the records disagree (debt `page-answer-second-click`, a page answer needs a second approval). In the cloud a coordinator starts lanes with no card. The card is the one difference seen so far, and the probe measures it.

Incidents:

- 2026-10-26 21:13 CDT: the degen orchestrator on the Mac started four lanes with `start_session`. The owner had to accept each one, even in Bypass permissions mode.
- 2026-11-02 11:18 CST: three lane cards on the apartment run dropped `source_branch` and `branch_name`. Two lanes started from main, not from their branch.

Mechanized: no. A check would have to tell a lane from an agent at the point it starts. The start call carries no lane marker.

Cost, per `outcomes-mechanize-rules`: none. It binds each session that starts another: the Coordinator, and any session on the start-lane mod route (that route's cost is in `start-lane-mod`). The rule itself starts no process and writes no file.

Kind: process
Home: rule:parallelism-own-lane-orchestrator
