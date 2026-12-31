#!/usr/bin/env python3
"""PreToolUse judge for an Edit or Write of prose, against speak-rewrite-superseded-in-place,
rulings-declare-kind and the one-time yes rule (decision questions-go-to-owner: a one-time yes never goes in a
decision record). One command hook replaces the two `type: prompt` hooks on Edit and Write. An
`if` path glob can filter a prompt hook, but a prompt hook takes no effort and cannot read the
override file.

Only a path with a `decisions` folder segment (either slash, any case) is judged. Any other
path exits 0 at once with no output and no model call. The model call is `decision_watch.invoke_model`,
the one home for it.

A model answer {"ok": false, "reason": R} refuses through guard_core.refuse(), so an owner override lifts it
(decision owner-override). The deny holds R. Any model error, timeout or
odd answer fails open: no output, exit 0, so a judge outage never stops an edit of a Markdown file.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def invoke_model(*args, **kwargs):
    """The model call. decision_watch loads on the first call, so a skipped path never pays for it.
    A module-level name, so a test can replace it."""
    from decision_watch import invoke_model as home
    return home(*args, **kwargs)


RULE = "prose-judge"
RULE_CITE = ("(decision rulings-declare-kind, each ruling in a decision record declares its kind) "
             "(rule speak-rewrite-superseded-in-place, superseded text is rewritten in place) "
             "(decision questions-go-to-owner, a one-time yes never goes in a decision record: it goes in "
             "roadmap/rulings/ with its step, or `once:<act>` in the feedback log)")
# The call waits the command-hook-timeout row's time left: the row less one full hang stop less the time since main() started
# (limits.judge_seconds_left), so its judge-call line is written before the app's cut (ruling 92). The judge fails open on a
# timeout or an unreadable limits file, as it does on the app's kill. The row is read when the call runs, so a path the judge
# skips loads no module, and an unreadable limits file fails open in main's try (the same path as a model error).


def model_timeout(started):
    """The model call's limit: the time left of its hook (limits.judge_seconds_left), counted from `started`, the time.monotonic reading
    at the start of main()."""
    import limits  # the one reader of the fixed limits (hooks/limits.json)
    return limits.judge_seconds_left(started)


OK_SHAPE = {"ok": (True, False)}

COMMON = (
    "Rule: speak-rewrite-superseded-in-place (superseded text is rewritten in place; no story, no old quote, "
    "and no superseded ruling kept beside the new one). "
)
ONE_TIME = (
    "Rule: questions-go-to-owner (a one-time yes, the owner's yes to one act that ends, such as one merge, edit, session or run, "
    "never goes in a decision record. Refuse only new text that adds one; its homes are an entry in "
    "roadmap/rulings/ that names its step, or `once:<act>` in the session's feedback log, and the reason names "
    "both. Allow: a standing grant (what any session may do, again and again), also one for all the sessions of "
    "one named job, though it ends with that job; a rule or choice about how things work, with his quote and date; "
    "his ask or yes to build a named guard, check or feature, in that thing's own record, and the whole line "
    "that records it; a quote that a live settings.json entry or limits.json row rests on; a line that old_string "
    "already held, kept or moved; the trim of a used-up yes. You see only the change, so when unsure, allow). "
)
TAIL = (
    "Block only on a clear breach; when unsure answer {\"ok\": true}. Reply JSON only: {\"ok\": true} or "
    "{\"ok\": false, \"reason\": \"<rule id and the fix, one line>\"}."
)
RULES = {
    "Edit": COMMON + ONE_TIME + (
        "Rule: rulings-declare-kind (refuse only an edit whose new text deletes a `Plan:` or `Home:` line, or "
        "adds a second ruling section to a record; the fix is to move that ruling to its own record. "
        "A record has one `Kind:` line, and the lint counts it, so never refuse an edit for a `Kind:` "
        "line; you see only the changed text). "
    ) + TAIL,
    "Write": COMMON + ONE_TIME + (
        "A Write shows no old text, so when the record may already have held the line, allow: a long record that "
        "describes built work, with the line inside its older text, may have held it. A short record that is little "
        "more than that yes did not. "
        "Rule: rulings-declare-kind (refuse a decision record that has no `Kind: build` with "
        "`Plan: <path>#<slug> (<platform>)` lines, or `Kind: process` with a `Home:` line). "
    ) + TAIL,
}


def is_prose(path):
    parts = path.replace("\\", "/").lower().split("/")
    return "decisions" in parts[:-1]


def refuse(payload, tool, reason, verdict=None):
    """Refuse through guard_core.refuse(), which lets an owner override lift it. refuse() exits, so its
    exit is returned to main()'s caller as the hook's exit code. The refusal line's matched field opens with the
    durations of `verdict`, the model's answer (decision_watch.with_durations)."""
    text = reason + " " + RULE_CITE  # the one text both the refuse() path and the fallback print carry
    try:
        import guard_core
        guard_core.set_log_session(payload.get("session_id"))
        guard_core.set_override_context(payload.get("session_id"), payload.get("agent_id"), hook="prose_judge.py")
        guard_core.set_override_veto(lambda: False)  # a prose rule is no act that no override lifts
        import decision_watch  # loaded by the model call that gave the verdict
        guard_core.refuse(tool, "deny", RULE, text, decision_watch.with_durations(verdict))
    except SystemExit as done:
        return done.code or 0
    except Exception:  # no guard_core: no override can be read, so the refusal stands
        pass
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "deny",
                                             "permissionDecisionReason": RULE + ": " + text}}))
    return 0


def main():
    started = time.monotonic()
    try:
        hook = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        tool, args = hook.get("tool_name"), hook.get("tool_input")
        path = args.get("file_path")
        if tool not in RULES or not isinstance(path, str) or not is_prose(path):
            return 0
        if tool == "Edit":
            change = "old_string: %s\nnew_string: %s" % (args.get("old_string"), args.get("new_string"))
        else:
            change = "content: %s" % args.get("content")
        prompt = "Judge this edit to a file: %s\n%s\nfile_path: %s\n%s" % (tool, RULES[tool], path, change)
        verdict, error = invoke_model(prompt, timeout=model_timeout(started), shape=OK_SHAPE, row="prose judge",
                                      log_as=(tool, hook.get("session_id")))
    except Exception as exc:
        print("prose judge failed open: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        return 0
    if error:
        print("prose judge failed open: %s" % " ".join(str(error).split()), file=sys.stderr)
        import decision_watch  # loaded by the model call that failed
        decision_watch.emit_judge_alert()
        return 0
    if verdict.get("ok") is False:
        reason = verdict.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            reason = "prose judge: the edit breaks speak-rewrite-superseded-in-place."
        return refuse(hook, tool, reason, verdict)
    return 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
