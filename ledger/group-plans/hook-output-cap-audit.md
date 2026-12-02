# Our hook messages against Anthropic's 10,000-character cap (audit, Explore sonnet, Dec 2, 2026, main ec852c72db)

Outsider fact (code.claude.com/docs/en/hooks.md): a hook's additionalContext, systemMessage and initialUserMessage strings, and its plain stdout, are capped at 10,000 characters each, with no setting. Over the cap the session gets a file path and a preview of up to 2,000 characters. PreCompact stdout is excepted. Whether a Stop `{"decision":"block","reason"}` or a PreToolUse `permissionDecisionReason` is covered: unknown (the doc lists neither; our big messages use those two).

Result: no hook measured over 10,000 (fixed strings measured by import and AST scan; no hook was run). Six can pass it in code with no cap:
1. hooks/feedback_guard.py:1791-1792 (Stop, block reason): one entry per bad inbox item across all blocks (problems(), :1094-1133; :1110 quotes the whole line). Highest risk.
2. hooks/session_start.sh (SessionStart, stdout): tier line 2709 characters on cloud (:48), caution text up to 649, roster one line per row with no cap (own_session.py:399-401). Cloud total unmeasured, likely 5,000 to 7,000.
3. lint/report_guard.py:4379 (Stop): all reasons joined with no cap; refused-tool list (:3575) uncapped.
4. hooks/stall_watch.py:1730 (Stop, systemMessage and block reason): one row per quiet job, no cap.
5. hooks/precompact_handoff.py --reorient (stdout): premise id list (:1005) and feedback ids (:790) uncapped; bounded only by the handoff size limit.
6. hooks/local_time.py with MAILBOX_REPO set: mail.render (mail.py:344-348) one line per open message, no cap.
Unmeasured: reply_judge.py:476, call_judge.py, blind_brief.py, prose_judge.py, sendmessage_state.py print a model's reason unclipped; guard.py lists (guard_handoff.py:280, guard_merge.py:4000).
Safe: daily_note.py (240 per line), agent_brief.py (largest brief 1,550), config_watch.py, ci_wake.py (300 per line), reread_check.py (REWRITE_SHOWN 12).
No test pins an output length against 10,000. No recorded case of a truncated hook message found in docs, debts or notes.
