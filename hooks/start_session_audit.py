#!/usr/bin/env python3
"""PostToolUse audit of a desktop session start (docs/decisions/start-session-not-pretooluse.md).

After a start_session call, flags a start that earns any of three reasons: the calling session's handoff unread
(reread_check.unread_handoff, the guard's own read); a cloud start in claude-settings whose brief makes the session a lane
and gives no switch to a `lane/` branch (cloud_lane_without_branch);
a lane start (a prompt whose first line after the Grant line is the Lane brief line, as guard_merge reads it) that
names Opus when the calling session
holds no Opus override (override._take_opus) and no live timed override (override.timed_live, which counts a timed grant
scoped to the Opus rule), both read only, so nothing is spent. A lane's own Grant line is not an owner grant for Opus. An Opus override file that cannot be
read adds no flag. It flags no start for naming no model, or for Haiku: it cannot read the started
session's model, and the started session's own check refuses a first prompt above Sonnet (hooks/start_check.py). A flagged start prints
PostToolUse additionalContext that tells the calling session to stop the new session with interrupt_session or
archive_session. A start that passes prints nothing. It never refuses and never exits 2.

A lane start whose brief fails the guard's prior-work check (rule spawn-searches-existing-builds) also gets a note. The note
is no reason of a bad start. A proposal is told to fix the brief, a flagged start to put the hits in
the new start's brief, any other started session to be sent the hits, once per start.

The start check cannot run at PreToolUse: a PreToolUse matcher that covers start_session makes the desktop app show
the "Allow Claude to start the session?" card on every start, even in Bypass (anthropics/claude-code#103832). So the
check runs after the call and the model's only remedy is to stop the new session. A bad payload, a failed import or
any read error prints nothing: the audit fails open.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import own_session  # noqa: E402  the one home of the local id shape
from shared_names import SETTINGS_REPO, lane_head_refs  # noqa: E402  the one home of the repo name and the lane branch names


# A session id such as session_abc, or a local id (own_session._LOCAL_ID, the one home of that shape). The field name
# session_id and the word session_start are not ids.
SESSION_ID = re.compile(r"\bsession_(?!(?:id|start)\b)[A-Za-z0-9][A-Za-z0-9_-]*|\b" + own_session._LOCAL_ID)
# The ids a proposal's result names: a card that waits for the owner, so no session has started.
PROPOSAL_ID = re.compile(r"\b(?:task_id|proposal_id)\b")


def response_text(response, depth=0):
    """The text of a tool_response, read from a string, a content list, a dict's `content`, `result` or `text`, or
    a list of any of these. Anything else, or a nest deeper than four, gives ""."""
    if depth > 4:
        return ""
    if isinstance(response, str):
        return response
    if isinstance(response, list):
        return "\n".join(response_text(item, depth + 1) for item in response)
    if isinstance(response, dict):
        return "\n".join(response_text(response.get(key), depth + 1) for key in ("text", "content", "result"))
    return ""


def started(response):
    """False when the tool_response shows no session started: an error flag or a refusal, or a response that is not
    text, a list or a dict (a number cannot be read, so the audit says nothing)."""
    if not isinstance(response, (str, list, dict)):
        return False
    return not (isinstance(response, dict) and any(response.get(key) for key in ("is_error", "isError", "deny")))


def new_session(response):
    """The new session's id from the response text, or a phrase that says it is unread."""
    found = SESSION_ID.search(response_text(response))
    return found.group(0) if found else "id is unread"


def lane_from_prompt(tool_input):
    """True when the prompt reads as a lane brief, as the guard reads one (guard_merge.brief_hit): the first non-blank
    line, after an optional Grant line, starts with the Lane brief marker. start_session carries no tags, so the prompt
    is the only place a lane shows."""
    import guard_merge
    from shared_names import LANE_GRANT_MARKER
    prompt = tool_input.get("prompt")
    lines = [ln.strip() for ln in prompt.splitlines() if ln.strip()] if isinstance(prompt, str) else []
    if lines and lines[0].startswith(LANE_GRANT_MARKER):
        lines = lines[1:]
    return bool(lines) and guard_merge._BRIEF_MARKER_LINE.match(lines[0]) is not None


# A brief that makes its reader a lane in its own words, where no Lane brief line says it.
NAMED_LANE = re.compile(r"\byou are (?:a|the) lane\b|^\W*role: *(?:a )?lane\b", re.IGNORECASE | re.MULTILINE)
# The command that puts a checkout on a lane branch. A `lane/` name alone is no match: it may be another lane's branch.
LANE_BRANCH_SWITCH = re.compile(r"\bgit (?:switch|checkout)(?: -\S+)* " + re.escape(lane_head_refs("")[1]) + r"\S")


def cloud_lane_without_branch(payload, tool_input):
    """True when a start makes a cloud lane in claude-settings and its brief gives no switch to a lane branch. Guard rule
    merge-role-proof proves a cloud lane by that branch alone, so this lane could not mark its own pull request ready. The
    call has no field for a cloud session's branch, so the brief is the only place to say it. The repo is the call's
    `repository`, else the caller's own checkout; one that cannot be read is no flag."""
    prompt = tool_input.get("prompt")
    if tool_input.get("target") != "cloud" or not isinstance(prompt, str) or LANE_BRANCH_SWITCH.search(prompt):
        return False
    if not (lane_from_prompt(tool_input) or NAMED_LANE.search(prompt)):
        return False
    repo = tool_input.get("repository")
    if not repo:
        from git_reads import github_repo
        repo = github_repo(payload.get("cwd") or os.getcwd())
    return isinstance(repo, str) and repo.lower() == SETTINGS_REPO.lower()


def lane_opus_without_grant(payload, model="opus"):
    """True when the calling session holds no grant for a lane start on `model` (Opus or Fable) now: neither a held model
    that covers a general-purpose role on that model (override._take_opus, as the guard reads a create_session) nor a live
    timed override (the one override.take lifts the refusal with). Both are read only, so nothing is spent. A file that
    cannot be read is no flag."""
    import override
    sid, at = payload.get("session_id"), override.now()
    return (override._take_opus(sid, "general-purpose", at, model=model) is None
            and not override.timed_live(sid, at, override.OPUS_RULE))


def proposal_input(payload, proposal_id):
    """The input of the proposal call that `proposal_id` names, read from the caller's transcript, or None when it is unread.
    A proposal's tool_use line holds no task id, only its result does, so the two pair by tool_use_id: the start_session call
    whose result names the id and whose input has no proposal_id (a start that carries proposal_id is no proposal). Read
    backward, so a result is seen before its call, and only as far as start_check.START_CALLS_READ start calls
    (start_check.start_call_names)."""
    import override
    import start_check
    # The line filter is a plain substring (cheap). The whole-token test (task_ab is not found inside task_abcd) runs on
    # the result's decoded text, since JSON escapes (\n, \t, \uXXXX) would hide a token that follows such a character.
    names = start_check.start_call_names()
    only = re.compile(b"|".join(re.escape(x.encode("utf-8")) for x in (proposal_id, *names)))
    named = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(proposal_id) + r"(?![A-Za-z0-9_])")
    answered, seen = set(), 0
    for record in override._records_backward(payload.get("transcript_path"), only=only):
        for item in start_check.content_items(record):
            if item.get("type") == "tool_result" and named.search(response_text(item.get("content"))):
                answered.add(item.get("tool_use_id"))
            elif item.get("type") == "tool_use" and item.get("name") in names:
                seen += 1
                call = item.get("input")
                if isinstance(call, dict) and "proposal_id" not in call and item.get("id") in answered:
                    return call
        if seen >= start_check.START_CALLS_READ:
            break
    return None


def judged_input(payload, tool_input):
    """The input the lane flag judges. A start that carries proposal_id runs a card whose arguments the proposal holds, so
    its input is the proposal's with the start's own keys laid over it; a proposal that cannot be read leaves the start's
    own keys."""
    proposal_id = tool_input.get("proposal_id")
    if not (isinstance(proposal_id, str) and proposal_id.strip()):
        return tool_input
    own = {key: value for key, value in tool_input.items() if key != "proposal_id"}
    proposal = proposal_input(payload, proposal_id.strip())
    return own if proposal is None else {**proposal, **own}


def prior_work_note(payload):
    """The note for a lane start whose brief fails the prior-work check (guard_merge._prior_work_verdict), or "". A start
    that carries proposal_id runs a card, whose brief was noted when it was proposed. A check that cannot run is no note.
    A start flagged as bad (`start_flagged`) is to be stopped, so its hits go in the brief of the new start."""
    tool_input = payload.get("tool_input")
    try:
        if not isinstance(tool_input, dict) or "proposal_id" in tool_input or not lane_from_prompt(tool_input):
            return ""
        import guard_merge
        prompt = tool_input.get("prompt")
        verdict = guard_merge._prior_work_verdict(prompt, "lane start", payload.get("transcript_path"), False,
                                                  payload.get("session_id"))
        if verdict is None:
            return ""
        text = response_text(payload.get("tool_response"))
        if PROPOSAL_ID.search(text) and not SESSION_ID.search(text):
            action = "fix the brief before the card runs"
        elif payload.get("start_flagged"):
            action = "run the search and put the hits in the brief of the new start"
        else:
            action = "run the search and send the hits to the new session"
        return "Prior work note: this is a %s. Please %s.%s (rule spawn-searches-existing-builds)" % (
            verdict[0], action, guard_merge.ready_command(prompt))
    except Exception as err:  # the flag of a bad start must still print
        sys.stderr.write("start_session_audit: prior-work note: %s\n" % err)
        return ""


def reasons(payload):
    """The flags a start earns, as short phrases: a lane start with Opus or Fable and no owner grant, a cloud lane with no lane branch, and an unread handoff.  (model-row-ok: says what the start checks flag, not a role's row)
    Empty for a start that passes."""
    from reread_check import unread_handoff
    found = []
    tool_input = payload.get("tool_input")
    judged = judged_input(payload, tool_input) if isinstance(tool_input, dict) else None
    model = judged.get("model") if judged is not None else None
    if isinstance(model, str) and model.strip() and lane_from_prompt(judged):
        import override
        family = override._family(model)
        if family in override.ABOVE_SONNET and lane_opus_without_grant(payload, model):
            found.append("it is a lane start that names %s with no owner grant for %s" % (model, family.capitalize()))
    if judged is not None and cloud_lane_without_branch(payload, judged):
        found.append("its brief makes it a cloud lane and names no lane branch, so it cannot mark its own pull request ready: add "
                     "`git switch -c lane/<step>` to the brief (when the start is still a card, withdraw it with dismiss_task)")
    unread = unread_handoff(payload)
    if unread:
        found.append("the calling session had not read its handoff (%s) after compaction" % unread)
    return found


def stop_line():
    """The remedy: the two tools that end a session, named as the repo's remote server names them."""
    from shared_names import REMOTE_SERVER
    return "call %s__interrupt_session or %s__archive_session on it now" % (REMOTE_SERVER, REMOTE_SERVER)


def context_text(session, found, printed=""):
    """The stop line first, then one reason per line. A long list keeps its first reasons through hook_text and says
    how many it left out. A broken helper must not silence the message, so it falls back to a plain join."""
    head = ("The session you just started (%s) is a bad start. Stop it: %s. Then start it again with a good start. "
            "The reasons:" % (session, stop_line()))
    items = ["- " + reason for reason in found]
    tail = "(decision start-session-not-pretooluse, start_session is checked after the call)"
    try:
        import hook_text
        return hook_text.fit(head, items, tail, "hooks/start_session_audit.py reasons()", "additionalContext",
                             printed=printed)
    except Exception:
        return "\n".join([head] + items + [tail])


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        from start_check import start_call_names
        if not isinstance(payload, dict) or payload.get("tool_name") not in start_call_names():
            return 0
        if not started(payload.get("tool_response")):
            return 0
        found = reasons(payload)
        payload["start_flagged"] = bool(found)
        note = prior_work_note(payload)
        parts = [note] if note else []
        if found:
            parts.insert(0, context_text(new_session(payload.get("tool_response")), found, printed=note + "\n" if note else ""))
        if parts:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "\n".join(parts)}}))
    except Exception as err:   # fail open: a hook that cannot read says nothing
        sys.stderr.write("start_session_audit: %s\n" % err)
    return 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
