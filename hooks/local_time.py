#!/usr/bin/env python3
"""UserPromptSubmit, SubagentStart and PostToolUse hook: tell the session the time in US Central (America/Chicago). On UserPromptSubmit it also saves each owner message to the session's feedback inbox. After an ArtifactData read of `answers` it saves a waiting-page note to the same inbox.

Modes:
- UserPromptSubmit: Tells the session the time in US Central, and saves the owner's message to the
  session's inbox file (decision owner-feedback-inbox).
  A prompt whose first word is `override` also grants a one-act owner override, and the rest is the
  reason, logged to guard.log. `override <n>[m|h]` and `override off` mean that only as the whole prompt.
  The owner's `in service <name>`, `in service here <name>` and `in service off [<name>]` words print one line too
  (override.grant_service; decision in-service).
  The owner's `brake light|normal|turbo [8h|30m]` words write the load brake's mode file and print one line too
  (override.grant_mode; decision machine-load-brake).
  A plain typed ask that holds the word `override` may grant one too, after a model call
  (decision owner-override; hooks/override.py). It prints one more line.
  When the session's folder is gone, it also prints a line that says so.
  When a typed message ends a `!!` or `??` title code, it prints the rename line (decision session-title-status).
- --agent: Gives an agent the time in US Central as context. settings.json no longer runs it at SubagentStart,
  because hooks/agent_brief.py prints the same text (`agent_context`) in the brief. The flag stays for a session that
  read its hook list before that change.
- --page-note: After an ArtifactData read of one waiting-page answer, saves the owner's note and each message added to it to the session's inbox, like a chat message (decision owner-feedback-inbox). It prints no time line.

A typed message also fast-forwards the session's clean checkout to origin/main (hooks/clean_forward.py, which states the
cost; decision fast-forward-clean-start). It prints a line when the checkout moved.

Sessions speak times in US Central, 24-hour clock (decision local-time-central). Prints one line, for example "Local time: YYYY-MM-DD 21:40 CDT (UTC-05:00) Later times: run ~/.claude/bin/now-central. In a send_message, SendMessage or `mail send` write `@@NOW@@` and the clock fills it; elsewhere use `now-central --fill`. Never from memory."
The pointer follows the time line on the same line. The inbox stamp and `line()` carry no pointer. The helper bin/now-central prints later times from this module's clock.
Plain stdout is context for UserPromptSubmit. SubagentStart takes context only as JSON, so
`--agent` prints `hookSpecificOutput` with `additionalContext` (Claude Code hooks reference).
A prompt turn holds all its output until the run ends (`Printed`). When a judge call failed in this process, the output is
instead one JSON object: the shared alert as `systemMessage`, and as `additionalContext` the judge line, then the held text (decision judge-fail-alert;
decision_watch.emit_judge_alert). The object is the whole of stdout, so no line follows it.
The US rule is coded here, not read from zoneinfo: Windows Python often has no tz database.
Advisory, fail-open: any error prints one stderr line and exits 0.

A typed prompt that says "prior work" also prints the search command (decision check-before-add, "The words trigger the search").
This hook is also the owner feedback inbox's capture (decision owner-feedback-inbox). Each UserPromptSubmit prompt that
passes the skips below is appended verbatim, less any app block ahead of the typed words, to <config dir>/handoffs/<session_id>.inbox.md, with its Central time, in a
backtick fence longer than any backtick run in the text. No word opens or closes capture. Three prompts are never saved.
A notice or an agent hand-back (a prompt that starts with a shared_names.MACHINE_TAGS entry; an app block ahead of typed
words is cut and the words are saved, unless they are a notice or a started session's seed, _past_app_blocks). A prompt that is only a
bash-input echo (`<bash-input>`, `<bash-stdout>` and `<bash-stderr>` records, the trace a `!` command leaves): it holds no
word of the owner's own. A session's own timed check-in (is_harness_prompt): its own transcript record (payload
transcript_path) is not an owner's typed turn, and no user or assistant record follows it. A paste-only prompt is saved,
since the owner may send a paste as the message. A tag quoted in owner words, or owner words beside a record, keep the whole
prompt (decision owner-feedback-inbox). A prompt whose record cannot be found or read is saved.
A prompt that reached the session while it ran (its own record is a `queued_command` attachment, the owner's words
typed mid-turn) leaves one key in `<session_id>.inbox.mid` (mid_key). The Stop guard reads the file and asks for an item
for each such message, burst or not (decision owner-feedback-inbox, "Burst"). It adds no read: the record comes from the
tail read the check-in skip already makes. A record not on disk yet leaves no key.
After a save, capture writes `<session_id>.inbox.repo` once, when the payload cwd is inside a git
repo (a `.git` found by walking up; no process starts): the real path of the cwd. The Stop guard reads
it to find other sessions' inboxes of the same repo (decision owner-feedback-inbox, "Repeats"). Cost:
one small file per session.
`--agent` never reads stdin and never saves. The Stop guard that reads the inbox, and decides which
messages need items, is feedback_guard.py. LOCAL_TIME_NOW (ISO-8601 with an offset) replaces the
clock; tests set it.

`--page-note` is the waiting page's capture (PostToolUse, matcher ArtifactData). It acts only on a
`get` of collection `answers`: the routing session's re-read of `answers/<id>`, just before it routes
the answer, so an undone or withdrawn answer is never saved. A `list`, `query`, write or other tool
saves nothing. It collects every string in `tool_response` (a str, content blocks, nested dicts). A
line that loads as a JSON object with a dict `data` is a document. Only one-line JSON documents in
text are read: a dict-shaped or pretty-printed document saves nothing. A document with `data.parked` true (a
parked-line act, `answers/park.<id>`) saves nothing: its note is the entry's own text, not the owner's words. Each other
document holds the owner's messages: `data.messages`, a list of {text, at} whose first entry is the note
at `data.at`, else `data.note` at `data.at`. Each message whose text is a string, non-empty after strip
and not `accepted pick`, becomes one inbox block, stamped with its own `at` in Central (the clock when
`at` does not parse), with the text `Waiting page note, item <n> (<item>): <text>`. The label joins the
text's first line, so it adds no line. A read with `out_dir` returns file paths only, so it saves nothing. Each saved message leaves a key
`<url>|<doc_id>|<at>` in `<session_id>.inbox.pagenotes`, and a key already there saves nothing. A failed
save prints a PostToolUse `additionalContext` saying the note was not saved. Cost: one process start
per ArtifactData call. Files are written only when a read of `answers` returns a new note: the inbox
and the pagenotes file. `bin/mail take` saves a captured answer's note through the same function (save_page_notes),
with the mail's address in the key.

Each UserPromptSubmit also prints the behind-main line when clean_forward.behind_line, which states the cost, gives one.

Each UserPromptSubmit in a repo with a waiting page also prints the page-behind or freshness-unknown line, once per session
per version of main's page.html (decision page-stale-publish; stale_pages.turn_line). A checkout with no extras file reads the
default branch's file. A hosted repo (lint/layout.py hosted_page) prints no line. A repo with a swlshiv origin and the default
record branch pays one `git show` of its page mark only when a line is about to print, which the counts below leave out.
Cost per prompt, git starts measured: a repo with no extras file and no origin/HEAD ref, origin/main ref
or packed-refs takes a walk up to `.git` and a few file checks, with no git and no import of the page tool. A repo whose extras
file names no page returns after that file read, with the page tool imported and no git. Any other repo with nothing changed imports the page tool and reads the extras file, imports the record branch reader and takes a few stats, with no git. git runs, read-only, only when the session first
checks or the settings clone's origin/main ref or FETCH_HEAD, the repo's record branch ref on origin, origin/HEAD or origin/main, a
packed-refs file, the local page stamp or the url in the repo's extras file changed since: 2 starts with an extras file that
names a page (TURN_GIT_BOUND, the test's bound), 3 with no extras file and origin/HEAD set, 4 with no origin/HEAD, at most 2
in a repo whose default branch names no page. <session_id>.pagecheck is then rewritten. <session_id>.pageshown, the mark, gets
one line when the line prints; if the mark cannot be written, the line prints and no check file is written. No fetch, no timer.

Each UserPromptSubmit that may save starts the session-state writer detached (hooks/session_state.py; decision
session-state-ref, "Cost"): the prompt waits on no network for it.
"""
import hashlib
import json
import os
import re
import stat
import sys
from datetime import datetime, timedelta, timezone


CST = timedelta(hours=-6)
# The inbox heading and stamp, written here and read by feedback_guard.py.
HEADING_PREFIX = "### "
STAMP_FORMAT = "%Y-%m-%d %H:%M"
STAMP_ZONES = {"CDT": "UTC-05:00", "CST": "UTC-06:00"}  # zone name -> offset text
# Matches a stamp; groups 1 and 2 are its hour and minute. It mirrors STAMP_FORMAT.
STAMP_PATTERN = r"\d{4}-\d{2}-\d{2} (\d{2}):(\d{2}) (?:%s) \((?:%s)\)" % (
    "|".join(STAMP_ZONES), "|".join(re.escape(o) for o in STAMP_ZONES.values()))


def nth_sunday(year, month, n):
    d = datetime(year, month, 1, tzinfo=timezone.utc)
    d += timedelta(days=(6 - d.weekday()) % 7 + 7 * (n - 1))
    return d


def clock():
    """The hook's clock: LOCAL_TIME_NOW (ISO-8601 with an offset) when set, else the real time."""
    try:
        at = datetime.fromisoformat(os.environ.get("LOCAL_TIME_NOW", ""))
        return at if at.tzinfo else at.replace(tzinfo=timezone.utc)
    except ValueError:
        return datetime.now(timezone.utc)


def central_parts(at):
    """(local time, zone name) in US Central for an instant: the one home of the DST rule below."""
    now = at.astimezone(timezone.utc)
    # US rule since 2007: DST runs from 02:00 CST on the 2nd Sunday of March (08:00 UTC)
    # to 02:00 CDT on the 1st Sunday of November (07:00 UTC).
    start = nth_sunday(now.year, 3, 2).replace(hour=8)
    end = nth_sunday(now.year, 11, 1).replace(hour=7)
    dst = start <= now < end
    local = now + CST + (timedelta(hours=1) if dst else timedelta())
    return local, "CDT" if dst else "CST"


def line(clock=clock):
    local, name = central_parts(clock())
    return "Local time: %s %s (%s)" % (local.strftime(STAMP_FORMAT), name, STAMP_ZONES[name])


def central_hhmm(at):
    """`HH:MM CDT` (or CST) for an instant: the time line's own clock, cut to the end of an override.
    A display helper that never raises: anything that is not a datetime (or one out of range) gives "", not a guessed time."""
    try:
        return " ".join(line(lambda: at).split()[3:5])
    except (AttributeError, TypeError, ValueError, OverflowError):
        return ""


def central_full(at):
    """`YYYY-MM-DD HH:MM CDT` (or CST) for an instant: the stamp without the offset text."""
    local, name = central_parts(at)
    return "%s %s" % (local.strftime(STAMP_FORMAT), name)


def central_iso(at, seconds=True):
    """`YYYY-MM-DDTHH:MM:SS-05:00` (or -06:00) for an instant: ISO-8601 with the Central offset.
    `seconds=False` drops the seconds, as a refusal's reason prints the time.
    A display helper that never raises: anything that is not a datetime (or one out of range) gives "", not a guessed time."""
    try:
        local, name = central_parts(at)
        return local.strftime("%Y-%m-%dT%H:%M:%S" if seconds else "%Y-%m-%dT%H:%M") + STAMP_ZONES[name][len("UTC"):]
    except (AttributeError, TypeError, ValueError, OverflowError):
        return ""


# The fill marks and the Central form each one stands for. bin/now-central --fill, bin/mail send and
# hooks/send_fill.py are the callers.
FILL_TOKENS = (("@@NOW@@", central_hhmm), ("@@NOW:full@@", central_full), ("@@NOW:iso@@", central_iso))


def fill(text, at):
    """`text` with each fill mark replaced by the Central time of the instant `at`, through the helpers above:
    `@@NOW@@` is central_hhmm, `@@NOW:full@@` is central_full, `@@NOW:iso@@` is central_iso. Other text is kept as it is."""
    for token, form in FILL_TOKENS:
        text = text.replace(token, form(at))
    return text


def service_line(result):
    """The context line for an in service result (override.grant_service): the grant, its end, or the name no grant may
    take. Each names the name, so the owner sees every change to what is in service."""
    kind, name = result[0], result[2]
    if kind == "service":
        reach = "this session and its agents" if result[3] else "every session"
        return ("In service: %s is off for %s until you type `in service off %s`. Each lift prints `in service: %s`."
                % (name, reach, name, name))
    if kind == "service-off":
        if not name:
            return "In service: all ended (%d)." % result[3]
        return "In service: %s ended." % name if result[3] else "In service: %s was not in service." % name
    return "In service: %s grants nothing: %s." % (name, result[3])


def brake_line(result):
    """The context line for an override.grant_mode result: the mode the load brake now judges by and when it ends, Central time,
    so the owner sees every switch."""
    kind, until, mode = result
    if kind == "brake-off":
        return "Brake mode: normal (the mode ended)."
    ends = "until %s" % central_full(until) if until else "until you type `brake normal`"
    return "Brake mode: %s %s. It changes the CPU limits of the load brake only; memory and disk stay as they are." % (mode, ends)


def override_line(result):
    """The context line for a grant() result: names the override and when it ends, Central time."""
    kind, until = result[:2]
    if kind in ("brake", "brake-off"):
        return brake_line(result)
    if kind == "off":
        return "Override: ended."
    if kind in ("service", "service-off", "service-refused"):
        return service_line(result)
    if kind == "opus-off":
        return "Opus override: ended."
    if kind == "model-off":
        return "Model override: %s ended." % result[2]
    if kind in ("opus", "model"):
        roles = " and ".join(result[2]) if isinstance(result[2], list) else result[2]  # one role, or a list of 2 or more
        held = result[4]
        ends = ("the next report or your next prompt, at %s at the latest" if result[3] else "%s") % central_hhmm(until)
        who = "%s agents" % roles if roles else "every agent"
        return ("Model override: %s run on %s until %s. Each reply that starts agents until then carries the line `Model %s "
                "is on for <why>; say \"no %s\" to end it.` (the turn-end check)." % (who, held, ends, held, held))
    rule = result[2] if len(result) > 2 else None  # a scoped grant names its rule
    if kind == "once":
        if rule:
            return ("Override: the next refusal of %s goes through, once. It ends at %s if unused."
                    % (rule, central_hhmm(until)))
        return "Override: the next refused act goes through, once. It ends at %s if unused." % central_hhmm(until)
    if rule:
        return "Override: every refusal of %s goes through until %s." % (rule, central_hhmm(until))
    return "Override: every refused act goes through until %s." % central_hhmm(until)


def inbox_paths(session_id):
    """(inbox, turn state) for a session, or None when the id cannot be a file name. The one home
    of these paths: feedback_guard.py calls it. swlshiv_precompaction owns the handoffs folder."""
    base = _session_base(session_id)
    return None if base is None else (base + ".inbox.md", base + ".inbox.turns")


def _session_base(session_id):
    if not re.fullmatch(r"[\w.-]+", session_id or "") or session_id.startswith("."):
        return None
    import swlshiv_precompaction
    return os.path.join(os.path.dirname(swlshiv_precompaction.handoff_path(session_id)), session_id)


def report_marker_path(session_id):
    """The file report_guard.py writes when it refuses a report for a missing report or a wrong model name, or None. Same folder
    as the inbox files."""
    base = _session_base(session_id)
    return None if base is None else base + ".report-block"


def notification_marker_path(session_id):
    """The file report_guard.py writes when its notification-markup check blocks, or None. It holds nothing:
    the file's existence arms one re-check of the next stop_hook_active rewrite. Beside report_marker_path."""
    base = _session_base(session_id)
    return None if base is None else base + ".notification-block"


def repo_marker_path(session_id):
    """The sidecar that binds a session's inbox to the repo it worked in, or None. Beside the inbox:
    feedback_guard.py reads it to find other sessions' inboxes of the same repo."""
    base = _session_base(session_id)
    return None if base is None else base + ".inbox.repo"


def repo_root(start):
    """The nearest folder at or above `start` that holds `.git` (a folder, or a file in a linked
    worktree), or None. It starts no process."""
    here = os.path.realpath(start)
    while True:
        if os.path.exists(os.path.join(here, ".git")):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            return None
        here = parent


def bind_repo(session_id, cwd):
    """Writes the session's sidecar, the real path of `cwd`, once, when `cwd` is inside a repo.
    A sidecar that exists is left as it is."""
    marker = repo_marker_path(session_id)
    if marker is None or not isinstance(cwd, str) or not os.path.isdir(cwd) or repo_root(cwd) is None:
        return
    try:
        with open(marker, "xb") as f:
            f.write(os.path.realpath(cwd).encode("utf-8", "replace"))
    except FileExistsError:
        pass


def mid_turn_path(session_id):
    """The file of mid-turn message keys of a session, or None. Beside the inbox: feedback_guard.py reads it."""
    base = _session_base(session_id)
    return None if base is None else base + ".inbox.mid"


def mid_key(stamp, text):
    """The key of one saved message in the mid-turn file: its stamp and a hash of its words with white space folded, so
    the writer's text and the guard's parsed block text give the same key. The one home of the key."""
    words = re.sub(r"\s+", " ", re.sub("[\ud800-\udfff]", "\ufffd", text or "")).strip()
    return "%s %s" % (stamp, hashlib.sha1(words.encode("utf-8", "replace")).hexdigest()[:16])


def page_notes_path(session_id):
    """The file of page-note keys already saved for a session, or None. Beside the inbox."""
    base = _session_base(session_id)
    return None if base is None else base + ".inbox.pagenotes"


def save_message(inbox, stamp, text):
    """The one fenced write to the inbox, for a chat prompt and a page note. Returns None when saved,
    else the error text."""
    # JSON can carry a lone surrogate, which UTF-8 cannot encode: save U+FFFD in its place.
    text = re.sub("[\ud800-\udfff]", "\ufffd", text)
    try:
        fence = "`" * max([3] + [len(r) + 1 for r in re.findall(r"`+", text)])
        os.makedirs(os.path.dirname(inbox), exist_ok=True)
        with open(inbox, "ab") as f:  # bytes: "\n" stays "\n" on Windows, and the text stays verbatim
            f.write(("%s%s\n%s\n%s\n%s\n" % (HEADING_PREFIX, stamp, fence, text, fence)).encode("utf-8"))
    except (OSError, ValueError) as e:
        return str(e)
    return None


NOT_SAVED_REMEDY = "Jot it by hand into the handoff."


def not_saved(what, err):
    """The line that tells the session a capture failed. Stderr never reaches the owner or the session."""
    return "Feedback capture: this %s was not saved (%s). %s" % (what, err, NOT_SAVED_REMEDY)


def page_note_failure_text(failures):
    """The additionalContext of a page note that was not saved: the remedy first, then the reason of each failure.
    hook_text.fit keeps the remedy whole when the reasons pass the cap. A helper that will not load must not
    silence the message, so it falls back to the plain join."""
    reasons = "Feedback capture: this page note was not saved (%s)." % "; ".join(failures)
    try:
        import hook_text
        return hook_text.fit(NOT_SAVED_REMEDY, [reasons], "", "the handoff inbox", "additionalContext")
    except Exception:
        return "\n".join([NOT_SAVED_REMEDY, reasons])


def _only_blocks(tag, text):
    """True when `text` is one or more blocks of `tag` with only whitespace between them. A prompt of
    whitespace alone has no block, so it is saved. A block body never holds its own closing tag, so
    owner words between two blocks cannot hide inside one match."""
    block = r"<(%s)(?: [^>]*)?>(?:(?!</\1>).)*</\1>" % tag
    return re.fullmatch(r"\s*(?:%s\s*)+" % block, text, re.S) is not None


def is_bash_input_echo(prompt):
    """True for a prompt that is only a bash-input echo. A paste-only prompt is owner input and is saved."""
    return _only_blocks("bash-input|bash-stdout|bash-stderr", prompt)


def own_prompt_record(prompt, transcript, titles=None, checkins=None):
    """(the prompt's own record, whether it is the last user or assistant record in the transcript's tail), or
    (None, False) when none is found. The record is the last one in the transcript's tail whose words equal the prompt
    (override._own_record). Unknown is (None, False): no path, an unreadable transcript, no matching record, or any error.
    Cost: one read of the transcript's last MiB (override._tail_scan gives the records and the last conversation offset
    from that one read, and the `titles` and `checkins` lists take the tail's custom titles and check-in texts)."""
    try:
        import override  # imported here, as grant_override does: the module loads only for an ordinary prompt
        found, last = override._tail_scan(transcript, titles, checkins)
        at = override._own_record(found, override._typed(prompt))
        rec = next((r for pos, r in found if pos == at), None) if at is not None else None
        return rec, rec is not None and last == at
    except Exception:
        return None, False


def is_harness_record(rec, is_last):
    """True when the prompt's own record (own_prompt_record) is a session's own timed check-in or other harness turn: it
    is not an owner's typed turn (override._owner_text: isMeta, promptSource "system", turnOrigin "scheduled"), and no user
    or assistant record follows it. A later conversation record means the hook is running for another prompt whose own
    record is not on disk yet, and the match is an old record: that prompt is the owner's, so it is saved. Attachment,
    queue-operation and hook records after the check-in do not count. Unknown is False, so the owner's words are saved."""
    try:
        import override
        return rec is not None and is_last and override._owner_text(rec) is None
    except Exception:
        return False


def is_harness_prompt(prompt, transcript):
    """True when the prompt is a session's own timed check-in (or other harness turn): see is_harness_record."""
    return is_harness_record(*own_prompt_record(prompt, transcript))


def is_mid_turn_record(rec):
    """True when the prompt's own record is the owner's words that reached the session while it ran: a queued_command
    attachment (lint/_transcript.py queued_prompt) that override._owner_text accepts, so a notice or a peer's note is not
    one. Unknown is False."""
    try:
        import override
        return isinstance(rec, dict) and rec.get("type") == "attachment" and override._owner_text(rec) is not None
    except Exception:
        return False


def mark_mid_turn(session_id, stamp, text):
    """Leaves the key of a saved mid-turn message in the mid-turn file. A failure goes to stderr: the message stays
    saved, and the guard then treats it as an ordinary one."""
    path = mid_turn_path(session_id)
    if path is None:
        return
    try:
        with open(path, "ab") as f:
            f.write((mid_key(stamp, text) + "\n").encode("utf-8"))
    except OSError as e:
        print("local_time: mid-turn key not saved: %s" % e, file=sys.stderr)


def _past_app_blocks(prompt):
    """(words, heads) for a prompt that an app block leads: what follows its app blocks (override._typed) and view
    element (_transcript.strip_view_note), so the owner's words behind them are saved, and the heads that mark that rest
    as no typed word (shared_names.BEHIND_BLOCK_HEADS). (prompt, None) when no block leads it, or when a helper cannot
    load: the notice skip then holds."""
    try:
        import override
        from shared_names import BEHIND_BLOCK_HEADS
        typed = override._typed(prompt)
        if typed == prompt:
            return prompt, None
        return override._transcript_module().strip_view_note(typed), BEHIND_BLOCK_HEADS
    except Exception:
        return prompt, None


def capture(raw, stamp, titles=None):
    """Saves one owner prompt to the inbox. `raw` is the hook's stdin as bytes. -> True when a person typed the
    prompt: it passed the inbox's skips, no frame (shared_names.BEHIND_BLOCK_HEADS) is at its head, and it is not the
    text of a check-in that the transcript tail sets. A `titles` list takes the custom titles of that tail."""
    hook = json.loads(raw.decode("utf-8"))
    prompt = hook.get("prompt")
    paths = inbox_paths(hook.get("session_id"))
    if paths is None or not isinstance(prompt, str):
        return
    try:
        from shared_names import MACHINE_TAGS  # stdlib only
    except ImportError:  # missing or stale helper: only the notice check degrades; capture and the grant run on
        MACHINE_TAGS = ()
    words, heads = prompt, MACHINE_TAGS
    if MACHINE_TAGS and prompt.strip().startswith(MACHINE_TAGS):
        words, behind = _past_app_blocks(prompt)
        if behind:
            heads = behind
            if not words.strip():
                return
    if heads and words.strip().startswith(heads):
        return  # a notice is not an owner message
    if is_bash_input_echo(words):
        return
    checkins = []
    rec, is_last = own_prompt_record(prompt, hook.get("transcript_path"), titles, checkins)
    if is_harness_record(rec, is_last):
        return  # a session's own timed check-in is no owner message
    try:
        from shared_names import BEHIND_BLOCK_HEADS
        import override
        typed = not words.strip().startswith(BEHIND_BLOCK_HEADS) and not override.is_checkin_text(prompt, checkins)
    except ImportError:
        typed = False  # unknown: the title keeps its code
    err = save_message(paths[0], stamp, words)
    if err is not None:
        print(not_saved("message", err))
        return typed
    if is_mid_turn_record(rec):
        mark_mid_turn(hook.get("session_id"), stamp, words)
    try:
        bind_repo(hook.get("session_id"), hook.get("cwd"))
    except (OSError, ValueError) as e:  # the message is saved; only the repeat check loses this inbox
        print("local_time: repo sidecar: %s" % e, file=sys.stderr)
    return typed


def title_line(raw, titles=()):
    """The title line that an owner's typed message calls for (hooks/title_status.py), or None."""
    try:
        import title_status
        return title_status.message_line(json.loads(raw.decode("utf-8")), titles)
    except Exception:  # advisory and quiet: the title keeps its code
        return None


# The owner's words for the search of what already exists (GLOSSARY.md "prior work", decision check-before-add).
PRIOR_WORK_WORDS = re.compile(r"\bprior[- ]work\b", re.I)
PRIOR_WORK_LINE = ('The owner said "prior work": before you build or answer, run `~/.claude/bin/item-search --prior-work '
                   '"<a few words for the job>"` and say what it found.')


def prior_work_line(raw):
    """The search command, when an owner's typed message says "prior work", or None. A quoted line and a leading app
    block are not his words. No process and no file."""
    prompt = json.loads(raw.decode("utf-8")).get("prompt")
    if not isinstance(prompt, str):
        return None
    typed = "\n".join(ln for ln in _past_app_blocks(prompt)[0].splitlines() if not ln.lstrip().startswith(">"))
    return PRIOR_WORK_LINE if PRIOR_WORK_WORDS.search(typed) else None


def checkout_move_line(raw):
    """An owner prompt fast-forwards the session's clean checkout to origin/main (hooks/clean_forward.py, decision
    fast-forward-clean-start). Prints its line when it moved. Advisory: an error goes to stderr."""
    try:
        import clean_forward
        text = clean_forward.forward(json.loads(raw.decode("utf-8")), prompt=True)
        if text:
            print(text)
    except Exception as e:
        print("local_time: checkout move: %s" % e, file=sys.stderr)


def _strings(obj):
    """Every string in a tool_response of any shape: a str, a list, a dict, nested."""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _strings(v)


def _documents(response):
    """The (doc_id, data) of each document in a get's text: a line that loads as a JSON object with a
    dict `data`. Banner lines are not documents."""
    for text in _strings(response):
        for ln in text.split("\n"):  # not splitlines(): U+2028 and U+0085 inside a note must not split it
            ln = ln.strip()
            if not ln.startswith("{"):
                continue
            try:
                doc = json.loads(ln)
            except ValueError:
                continue
            if isinstance(doc, dict) and isinstance(doc.get("data"), dict):
                yield doc.get("id"), doc["data"]


def _at_clock(at):
    """The instant of an answer's `at` (ISO-8601, `Z` or an offset), else the hook's clock()."""
    try:
        when = datetime.fromisoformat(at.replace("Z", "+00:00"))
        return when if when.tzinfo else when.replace(tzinfo=timezone.utc)
    except (ValueError, AttributeError):
        return clock()


def page_note_text(data):
    """The inbox text of one answer's note: a label, then the note on the same line."""
    n, item = data.get("n"), data.get("item")
    parts = []
    if n not in (None, ""):
        parts.append("item %s" % n)
    if item not in (None, ""):
        parts.append("(%s)" % item)
    return "Waiting page note%s: %s" % ((", " + " ".join(parts)) if parts else "", data["note"])


def _owner_messages(data):
    """(text, at) of each message the owner sent with one answer: its `messages` list of {text, at}, whose first entry
    is the note at the answer's `at`. An answer with no such list has one message, its note."""
    listed = data.get("messages")
    found = [(m.get("text"), m.get("at")) for m in listed if isinstance(m, dict)] if isinstance(listed, list) else []
    return found or [(data.get("note"), data.get("at"))]


def page_note(raw):
    """PostToolUse on ArtifactData: saves each new owner message of each answer a `get` of `answers` returned.
    Saves nothing for any other call. Prints a PostToolUse additionalContext JSON when a save fails."""
    hook = json.loads(raw.decode("utf-8"))
    inp = hook.get("tool_input")
    if (hook.get("tool_name") != "ArtifactData" or not isinstance(inp, dict)
            or inp.get("action") != "get" or inp.get("collection") != "answers"):
        return
    failures = save_page_notes(hook.get("session_id"), inp.get("url"), _documents(hook.get("tool_response")))
    if failures:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": page_note_failure_text(failures)}}))


def save_page_notes(session_id, source, documents):
    """Saves each new owner message of each (doc_id, answer data) in `documents` to the session's inbox, once per
    `source|doc_id|at` key: `--page-note` and `bin/mail take` call it. `source` is the page's url or the mail's address.
    Returns the error text of each note that was not saved, or None when there are notes and no inbox for `session_id`."""
    paths = inbox_paths(session_id)
    notes = []
    for doc_id, data in documents:
        if data.get("parked") is True:
            continue  # a parked act's note is the entry's own text, not the owner's words
        for note, at in _owner_messages(data):
            if isinstance(note, str) and note.strip() and note.strip() != "accepted pick":
                notes.append((doc_id, dict(data, note=note, at=at)))
    if not notes:
        return []
    if paths is None:
        return None
    keys_path = page_notes_path(session_id)
    try:
        with open(keys_path, "rb") as f:  # bytes, split on "\n" only: a key may hold U+2028 or "\r"
            seen = set(f.read().decode("utf-8", "replace").split("\n"))
    except OSError:
        seen = set()
    failures = []
    for doc_id, data in notes:
        at = data.get("at")
        key = "%s|%s|%s" % (source, doc_id, at)
        if "\n" in key or key in seen:
            continue
        stamp = line(lambda: _at_clock(at))[len("Local time: "):]
        err = save_message(paths[0], stamp, page_note_text(data))
        if err is not None:
            failures.append(err)
            continue
        seen.add(key)
        try:  # the note is saved: a failed key only risks one repeat
            with open(keys_path, "ab") as f:
                f.write((key + "\n").encode("utf-8", "replace"))
        except OSError as e:
            print("local_time: page note key: %s" % e, file=sys.stderr)
    return failures


def grant_override(raw, at):
    """Owner prompt `override`, `override <reason>`, `override <n>[m|h]` or `override off` (decision owner-override): grants
    or ends the session's override and prints one line. His end words (`no sonnet`, `opus off`) end a held model in grant()
    with no call. A prompt no keyword form grants goes to override.grant_model_ask, the plain model ask (`use opus for the
    reviewers`, `opus builders 2h`, `use sonnet for the audit`): one model call, only for an owner prompt that names a
    model. A yes for Opus or Fable that names no role also reads the owner's earlier typed prompts for the roles they name:
    one more model call, only after a yes and only when such a prompt exists; no role named means every role (decision
    owner-override). A prompt neither grants goes last to override.grant_override_ask, the plain override ask (`yes
    override that`): one model call, only for an owner prompt that holds the whole word `override` outside code spans and
    passes its gates, none otherwise. It also gives the result of a first-word `override` prompt that grant() deferred
    because its rest holds a length. At most one judge call per prompt, bar that scope read. Those calls are why the
    settings.json row has "timeout": 600 (limits row `local-time-hook-timeout`): the judge asks (up to 28 s) and then the
    mail check (up to 30 s: bounds 10, 10, 5, 5) run in one hook, and fit under it with room for process starts. 600 s is
    the owner's pick for now.
    A judge call that times out or fails gives no grant. It adds the alert to the turn's output (`Printed.release`).
    Any failure is one stderr line, no override."""
    try:
        hook = json.loads(raw.decode("utf-8"))
        import override
        result = override.grant(hook.get("session_id"), hook.get("prompt"), at,
                                transcript=hook.get("transcript_path"), source=hook.get("source"))
        if result is None:  # the owner's `in service ...` words: no override form reads them, and no judge is called
            result = override.grant_service(hook.get("session_id"), hook.get("prompt"), at,
                                            transcript=hook.get("transcript_path"), source=hook.get("source"))
        if result is None:  # the owner's `brake light|normal|turbo [8h|30m]` words: no override form reads them, and no judge is called
            result = override.grant_mode(hook.get("session_id"), hook.get("prompt"), at,
                                         transcript=hook.get("transcript_path"), source=hook.get("source"))
        if result is None:
            result = override.grant_model_ask(hook.get("session_id"), hook.get("prompt"), at,
                                              transcript=hook.get("transcript_path"),
                                              source=hook.get("source"))
        if result is None:
            result = override.grant_override_ask(hook.get("session_id"), hook.get("prompt"), at,
                                                 transcript=hook.get("transcript_path"),
                                                 source=hook.get("source"))
        if result is None:  # a relayed grant: a whole record the owner typed in the sender's chat, carried by an open step
            result = override.grant_relayed(hook.get("session_id"), hook.get("prompt"), at,
                                            transcript=hook.get("transcript_path"), cwd=hook.get("cwd"))
        if result:
            print(override_line(result))
    except (ValueError, AttributeError):
        pass  # stdin is no hook payload: capture() reports that once
    except Exception as e:  # advisory: the time line and capture still run
        print("local_time: override: %s" % e, file=sys.stderr)


MAIL_POINTER = "run `mail read` to list them all"


class Printed:
    """Stands in for stdout and holds what the turn prints until main ends. The mail list counts the held text, and main
    prints it as plain text, or inside one JSON object when a judge call failed (`release`)."""

    def __init__(self, out):
        self.out = out
        self.written = []

    def write(self, text):
        self.written.append(text)
        return len(text)

    def __getattr__(self, name):
        return getattr(self.out, name)

    def text(self):
        return "".join(self.written)

    def release(self):
        """Prints the held text to the real stdout once, after main has put it back. A judge call that failed this process
        (decision_watch.JUDGE_FAILURES, read from sys.modules only: this hook never imports it) turns the whole of stdout into
        one JSON object: the shared alert as `systemMessage`, and the judge line ahead of the held text as `additionalContext`.
        Otherwise each chunk goes out in its own try, so a chunk stdout cannot encode becomes one stderr line and the rest still print."""
        dw = sys.modules.get("decision_watch")
        output = {"hookEventName": "UserPromptSubmit", "additionalContext": self.text().rstrip("\n")}
        try:
            if dw is not None and dw.judge_alert():
                dw.emit_judge_alert({"hookSpecificOutput": output})
                return
        except Exception as e:  # the alert is advisory: the plain text still goes out
            print("local_time: judge alert: %s" % e, file=sys.stderr)
        for chunk in self.written:
            try:
                self.out.write(chunk)
            except Exception as e:
                print("local_time: print: %s" % (" ".join(str(e).split())[:120] or type(e).__name__), file=sys.stderr)


def mail_lines(raw, printed=""):
    """Prints the mailbox's open messages after the time line (hooks/mail.py). It starts no process of its own.
    PRINTED is what the turn has already put on stdout. Plain stdout has one cap for the whole turn (the stdout row of
    hooks/limits.json), so hook_text.fit cuts the list to what is left: the header stays, then the first messages, then a
    line naming `mail read`. mail.render is not cut, since bin/mail prints the whole list from it."""
    try:
        hook = json.loads(raw.decode("utf-8"))
    except ValueError:
        return
    try:
        import mail
        lines = mail.turn_start_lines(hook if isinstance(hook, dict) else {}, os.environ)
    except Exception as e:  # an unread mailbox shows as unknown, never as empty
        lines = ["mail unknown: %s" % (" ".join(str(e).split())[:120] or type(e).__name__)]
    if not lines:
        return
    try:
        here = os.path.dirname(os.path.realpath(__file__))
        if sys.path[0] != here:  # the helper and its limits file are the ones beside this hook, whatever an import put first
            sys.path.insert(0, here)
        import hook_text
        # print() adds a newline after the last line, so that newline counts as printed too.
        text = hook_text.fit(lines[0], lines[1:], "", MAIL_POINTER, "stdout", printed=printed + "\n")
    except Exception as e:  # the list prints whole: a cut that cannot run must not hide the mail
        print("local_time: mail cut: %s" % (" ".join(str(e).split())[:120] or type(e).__name__), file=sys.stderr)
        text = "\n".join(lines)
    print(text)


def _has_default_branch(root):
    """True when the files of `root` can name a remote default branch, whose extras file can name a page. No process."""
    import git_reads  # its file-only reader: a linked worktree's refs sit in the common git dir
    common = git_reads._common_dir_from_files(root)
    return common is not None and any(os.path.exists(os.path.join(common, name))
                                      for name in ("refs/remotes/origin/HEAD", "refs/remotes/origin/main", "packed-refs"))


def page_behind_line(raw):
    """Prints the page-behind line of the repo the payload's cwd is in (stale_pages.turn_line); the module docstring states
    the cost. The page tool and lint/layout.py load from this hook's own path, with no realpath, so an install's own
    folders are read. A copy of the hooks folder alone, a payload with no session id, or a repo with no page prints
    nothing. A checkout with no extras file prints from the default branch's extras."""
    saved = list(sys.path)
    try:
        hook = json.loads(raw.decode("utf-8"))
        cwd, base = hook.get("cwd"), _session_base(hook.get("session_id"))
        root = repo_root(cwd) if base and isinstance(cwd, str) and cwd else None
        if root is None:
            return
        own = os.path.isfile(os.path.join(root, ".claude", "layout-extras.json"))
        if not own and not _has_default_branch(root):
            return
        top = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        lint, tool = os.path.join(top, "lint"), os.path.join(top, "skills", "waiting-page")
        if not (os.path.isfile(os.path.join(lint, "layout.py")) and os.path.isfile(os.path.join(tool, "stale_pages.py"))):
            return
        sys.path.insert(0, lint)
        sys.path.insert(0, tool)  # stale_pages imports splice from its own folder
        import stale_pages
        text = stale_pages.turn_line(root, None, base)  # it reads the page's link: the extras file's, else the default branch's
        if text:
            print(text)
    except Exception as e:  # advisory: the time line, the capture and the mail still run
        print("local_time: page line: %s" % (" ".join(str(e).split())[:120] or type(e).__name__), file=sys.stderr)
    finally:
        sys.path[:] = saved  # stale_pages puts lint folders first; no later import of this hook may resolve there


def behind_main_line(raw):
    """Prints clean_forward.behind_line for the payload's session, which states the cost. Every prompt, a notice too: a
    lane is mostly driven by those. Advisory: an error goes to stderr."""
    try:
        import clean_forward
        hook = json.loads(raw.decode("utf-8"))
        text = clean_forward.behind_line(hook, _session_base(hook.get("session_id")))
        if text:
            print(text)
    except Exception as e:
        print("local_time: behind line: %s" % e, file=sys.stderr)


def cwd_gone_line(raw):
    """Prints one line when the payload's cwd no longer exists: the session's worktree was removed under it.
    A regular file is no folder a session stands in, so it counts as gone. A newline in the path shows as a
    backslash n, so the path cannot split the line. One stat, no child, no file. Any other stat error (a refused search, a bad path) means the check cannot
    tell, so it prints nothing. The remedy text is guard.py's SESSION_HOME_REASON, imported only here so a turn
    with a present cwd loads no guard."""
    try:
        cwd = json.loads(raw.decode("utf-8")).get("cwd")
    except (ValueError, AttributeError):
        return
    if not isinstance(cwd, str) or not cwd:
        return
    try:
        if stat.S_ISDIR(os.stat(cwd).st_mode):
            return
    except (FileNotFoundError, NotADirectoryError):
        pass
    except (OSError, ValueError):
        return
    cwd = cwd.replace("\n", "\\n")
    try:
        from guard import SESSION_HOME_REASON  # the remedy has one home; this hook holds no copy
        print("Session folder gone: %s. %s" % (cwd, SESSION_HOME_REASON))
    except Exception:  # the folder is known gone, so the line still goes out, with no remedy words of its own
        print("Session folder gone: %s." % cwd)


OLD_FLAG_ENDS = "2026-11-09"
# Printed after the time line only, never in the capture stamp. The helper is bin/now-central.
NOW_CENTRAL_POINTER = (" Later times: run ~/.claude/bin/now-central. In a send_message, SendMessage or `mail send` write `@@NOW@@` "
                       "and the clock fills it; elsewhere use `now-central --fill`. Never from memory.")


def agent_context(clock=clock):
    """The text `--agent` gives a spawned agent: the time line, then the pointer. hooks/agent_brief.py prints the same text."""
    return line(clock) + NOW_CENTRAL_POINTER


def save_state(raw, typed):
    """Starts the turn-start state save (hooks/session_state.py), which waits on nothing."""
    try:
        import session_state
        session_state.save(json.loads(raw.decode("utf-8")), session_state.TURN, typed=typed is True)
    except Exception as e:  # advisory: a state save never stops the lines around it
        print("local_time: state: %s" % e, file=sys.stderr)


def judge_note_line(raw):
    """Print, once, the note the reply judge saved for this session (shared_names.judge_note_path) and remove it.
    Cost: one file open per prompt, which finds no file on most."""
    from shared_names import judge_note_path
    path = judge_note_path(json.loads(raw.decode("utf-8", "replace")).get("session_id"))
    if not path:
        return
    taken = path + ".read"
    try:
        os.replace(path, taken)  # a note appended from here on starts a new file, so none is lost
    except FileNotFoundError:
        return
    with open(taken, encoding="utf-8") as f:
        note = f.read().strip()
    os.remove(taken)
    if note:
        print("Reply judge notes on earlier replies: " + note)


# The writing rule, shown on each prompt turn before the reply is written (decision restated-text-follows-home). A fixed
# pointer: the session already holds the rule's sentence from CLAUDE.md, and this path loads no rule reader (no file, no import).
WRITING_POINTER = " Write plainly (rule:output-write-in-ste): short sentences, everyday words, one reading."


def main(argv):
    out = sys.stdout
    seen = None  # the held stdout of a prompt turn; `--agent` and `--page-note` never hold any
    try:
        if "--page-note" in argv:
            page_note(sys.stdin.buffer.read())
            return 0
        now = clock()
        stamp = line(lambda: now)
        text = agent_context(lambda: now)
        # `--subagent` is the flag's old name, kept until OLD_FLAG_ENDS for a session that read its
        # hook list before the rename. Delete it on that day.
        agent = "--agent" in argv or "--subagent" in argv
        if agent:
            text = json.dumps({"hookSpecificOutput": {"hookEventName": "SubagentStart",
                                                      "additionalContext": text}})
        if not agent:
            sys.stdout = seen = Printed(out)  # the mail list is cut to the room the lines above it leave
        print(text if agent else text + WRITING_POINTER)
        if not agent:
            raw = sys.stdin.buffer.read()
            typed = False
            try:
                titles = []
                typed = capture(raw, stamp[len("Local time: "):], titles)
                if typed:
                    rename = title_line(raw, titles)
                    if rename:
                        print(rename)
                    search = prior_work_line(raw)
                    if search:
                        print(search)
                    checkout_move_line(raw)
            except Exception as e:  # a capture error never stops the grant
                print("local_time: capture: %s" % e, file=sys.stderr)
            save_state(raw, typed)
            behind_main_line(raw)  # after any move, so a moved checkout says nothing
            try:
                cwd_gone_line(raw)
            except Exception as e:  # a print error here (a path stdout cannot encode) never skips the later lines
                print("local_time: cwd gone: %s" % e, file=sys.stderr)
            grant_override(raw, now)
            try:
                judge_note_line(raw)
            except Exception as e:  # a note that cannot be read never stops the lines around it
                print("local_time: judge note: %s" % e, file=sys.stderr)
            page_behind_line(raw)  # before the mail list, so its cut counts this line
            mail_lines(raw, seen.text())
    except Exception as e:  # advisory hook: fail open; one stderr line shows in --debug
        print("local_time: %s" % e, file=sys.stderr)
    finally:
        sys.stdout = out
        if seen is not None:
            seen.release()
    return 0


if __name__ == "__main__":
    try:  # this hook fails open: the install can land local_time.py before its siblings
        import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    except ImportError:
        pass
    else:
        utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
