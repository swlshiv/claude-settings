# A start_session or SendMessage brief is never checked for prior work

**What.** A brief sent in a `start_session` call, or in a built-in `SendMessage` follow-up, is never read for a `Prior work:` line or a `bin/item-search --prior-work` run. The prior-work run check, merged in PR 4530, reads the run for Workflow spawns (Agent and Task calls get a hits block instead), and for lane starts and lane briefs sent through the remote `create_session` and `send_message` tools. Mistake: on 2026-12-16 (18:25-18:35 CST) a lane started eight read-only check sessions. Their briefs asked for a prior-work search with `gh pr list` and file reads. None of the eight transcripts holds a `--prior-work` run. Harm: the owner had to ask for a rerun.

**Where.** Two places, one per tool.

- `start_session` (`mcp__ccd_session__start_session`): `hooks/start_session_audit.py` `reasons()`, the PostToolUse audit (its matcher is in `settings.json`). Its three reasons are an unread handoff, a cloud lane with no lane branch and a lane start that names Opus or Fable with no owner grant. None reads prior work. No PreToolUse matcher lists `start_session`, so the audit can only flag it. No check can refuse it before the call (`SESSION_TOOL` in `hooks/guard_rule9.py`).
- Built-in `SendMessage`: `prior_work_lane_hit` in `hooks/guard_merge.py`. It tests only `BRIEF_TOOL` (`mcp__claude-code-remote__send_message`) and a create_session lane start. `SendMessage` is in the PreToolUse matcher in `settings.json`, so a refusal before the send is possible. Whether a lane brief reaches an agent that way in practice is unmeasured.

Neither tool reaches `spawn_search_check` in `hooks/guard_brief.py`, and neither gets the hits block an Agent call gets (`hooks/guard_inject.py`).

**Decision.** `spawn-searches-existing-builds` (a spawn names the prior work it searched). `start-session-not-pretooluse` (start_session is judged after the call, not before).

**Retire.** One red case set in `hooks/test_start_check.py`. It holds two kinds of case:

- A start_session call whose prompt is a brief with no backed `Prior work:` line. `reasons()` in `hooks/start_session_audit.py` flags it with a prior-work reason. A flag only, because a start cannot be refused before the call.
- A `SendMessage` call whose message opens with the lane brief line and has no backed `Prior work:` line. `prior_work_lane_hit` in `hooks/guard_merge.py` refuses it, once it reads `SendMessage` as well as `BRIEF_TOOL`.
- A passing case for each kind: the brief names a run in the session's transcript, and no flag or refusal follows.

Written at close, the red cases fail on the current code. The audit has no prior-work reason, and `prior_work_lane_hit` reads only `BRIEF_TOOL`. Test file: `hooks/test_start_check.py`.

Seen: 2026-12-16 x1
