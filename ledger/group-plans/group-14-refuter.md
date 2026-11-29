HOLDS WITH CHANGES (revise). The record and audit lanes stand. The guard lane (L2) has a failed premise and a simpler route the plan does not name.

Extra parts in the plan: line 63 (the planner's note on which commands it ran) and line 65 (its "Next"). I judged the plan without them.

Premises:
- P1 holds. PRs 2662 and 2663 closed unmerged; branches `spend-log-batch-decision` cb32cbba and `usage-brake-decision` 3390b431 still exist (REST and ls-remote).
- P2 holds. The 93% ruling and brake shape are at owner-decisions :284; 95% weekly is at :287. The branch draft still says 90/94 (origin/usage-brake-decision:docs/decisions/usage-brake.md:1).
- P3 is overstated. Desktop does have a per-session cost source: the mod reads `usage.cost?.usd` (mods/desktop-statusline/hooks/register.tsx:157), and the statusLine input carries `cost.*` (docs/decisions/hook-inputs-carry-token-counts.md:24). Only reading other sessions' cost on desktop is unmeasured.
- P4 is incomplete. A shell hook cannot call `get_usage`, but on desktop a mod gets `$.session.usage().rateLimits[].percentUsed` in process (register.tsx:117, :144). The step note says this too ("main reads rateLimits only in the desktop status line mod", step `usage-hook-read-measure`).
- P5 holds. Step `token-spend-sources` is blocked; cuts a and c are as the plan says.
- P6 holds. PR 3010 merged; PR 2904 closed unmerged.

Failed premise in L2:
- The red test "a start-session call at 95 is refused" cannot prove the live brake. No PreToolUse hook sees `start_session` (hooks/guard.py:3956-3959, :5395). The guard's test cases call judge() directly, so the test goes green while real session starts stay unbraked. Lanes start as sessions, so most new work gets past the brake.
- L2 must name this. One option is to put the usage check in hooks/start_session_audit.py, which runs after the call. The other is to record that the brake covers Agent and Workflow calls only.

Simpler route for L2 and Q3:
- Put the brake in the desktop status line mod, not guard.py. Its `on('tool.call', ...)` handler already intercepts Agent calls (register.tsx:214). It already reads the weekly percent and already warns at 95 (`WARN_AT`, :16).
- What this saves: no per-turn `get_usage` call (Q3 option a), no stale-reading case, and no new reader next to `own_session_read`. The usage read keeps its one home.
- What it gives up: the brake is not in the one load-brake home. It covers only surfaces the mod runs on.
- Unknown, and the first thing L2 must measure: whether a mod `tool.call` handler can refuse a call (no mod on main refuses one), and whether that handler sees `start_session`.
- Q3 as written ("Unanswered by the code") should become this measurement plus the choice between mod and guard.

Gaps:
- The 21:03 brake shape is more than "start no new work". It also says to bring running work to a saved point, push, and rewrite handoffs. Nothing in the plan mechanizes that. L1's record should say it stays prose.
- Q2 should mention the statusLine and mod cost sources before it offers the option to drop the log.
- Q1 blocks nothing. It can be a stated default (the account limit is the hard stop) in L1, not a question to the owner.

Unknown: whether the statusLine input carries rate limits on an account that has them. The only capture (hook-inputs-carry-token-counts.md:24) lists none, and that account's limits were not recorded.

Files:
- /Users/shivinate/Developer/claude-settings/hooks/guard.py
- /Users/shivinate/Developer/claude-settings/mods/desktop-statusline/hooks/register.tsx
- /Users/shivinate/Developer/claude-settings/docs/decisions/hook-inputs-carry-token-counts.md
- /Users/shivinate/Developer/claude-settings-gripes-owner-decisions.md