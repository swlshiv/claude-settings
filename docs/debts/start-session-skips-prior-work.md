# A start_session brief is never checked for prior work

**What.** A brief sent in a `start_session` call is never read for a `Prior work:` line or a `bin/item-search --prior-work` run. The prior-work run check, merged in PR 4530, reads the run for Agent, Task and Workflow spawns, and for lane starts and lane briefs sent through the remote `create_session` and `send_message` tools. Mistake: on 2026-12-16 (18:25-18:35 CST) a lane started eight read-only check sessions. Their briefs asked for a prior-work search with `gh pr list` and file reads. None of the eight transcripts holds a `--prior-work` run. Harm: the owner had to ask for a rerun. A follow-up sent with the built-in `SendMessage` is in the same gap (see Where).

**Where.** `hooks/start_session_audit.py` `reasons()`, the PostToolUse audit of `mcp__ccd_session__start_session` (its matcher is in `settings.json`). Its three reasons are the unread handoff, the missing model and the Opus lane start. None reads prior work. No PreToolUse matcher lists `start_session`, so the Agent-side check `spawn_search_check` in `hooks/guard_brief.py` never sees one (`SESSION_TOOL` in `hooks/guard_rule9.py`). The lane read `prior_work_lane_hit` in `hooks/guard_merge.py` tests only `BRIEF_TOOL` (`mcp__claude-code-remote__send_message`) and a create_session lane start. The built-in `SendMessage` is in the PreToolUse matcher, but no prior-work reader names it. Whether a lane brief reaches an agent that way in practice is unmeasured.

**Decision.** `spawn-searches-existing-builds` (a spawn names the prior work it searched). `start-session-not-pretooluse` (start_session is judged after the call, not before).

**Retire.** A flag, not a refusal, because a start cannot be refused before the call. A case in `hooks/test_start_check.py` passes a start_session call whose prompt is a brief with no backed `Prior work:` line to `reasons()`, and expects a prior-work flag. Written at close, it fails on the current audit, which has no such reason. A second case passes a brief that names a run in the caller's transcript and expects no flag. Test file: `hooks/test_start_check.py`.

Seen: 2026-12-16 x1
