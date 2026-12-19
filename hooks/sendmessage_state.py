#!/usr/bin/env python3
"""Before a SendMessage, a past-ruling check, a pass for replies and standing sessions, and a wording judge read the
call. Any refusal can be lifted by an owner override (decision owner-override), as it lifts every guard. The wording
judge never refuses: its finding is a note (below).

Rule: parallelism-no-mid-task-talk (a lane messages a peer only when the branch must hear
something that changes its work). Spec: docs/decisions/agent-model-cap.md, the SendMessage wording row.

- The past-ruling check runs first and calls no model. A message that settles a question ("settled",
  "no owner item", "already ruled", "already decided"; not after `not` or `n't`) and cites a decision gets a
  read of the `"ref":` lines under roadmap/rulings, in the repo of the payload's cwd: one `ref` listing, then
  one `grep` of the local ref `roadmap` and `origin/roadmap`, both when both exist; never a fetch. It refuses,
  rule `past-ruling`, when a ruling's supersedes ref names a cited decision. A ref that quotes a sentence
  refuses only when the message shares two of its key words; a bare-slug or docs-path ref with no sentence
  refuses always, and prose that names a decision with no sentence after it refuses never. Why: a
  reply that settles a lane's question on a superseded decision sends the lane the wrong way (incident: a
  reply cited a decision a later ruling had replaced). Cost: two git processes, only for a settling message
  that cites a decision; any other message starts none. A missing store allows silently; an unreadable
  store, or a payload with no cwd, allows with one stderr line.
- A send to a standing session, a reply, a send to an agent's id, and a message whose first non-blank line starts with
  `Act:` (a lane instruction) pass with no model call (the owner's fast loosening of the rule; the last two, owner,
  23:58 CST Dec 12, 2026). A reply: the target is the sender of a peer message record in the payload's own transcript, read in process
  (lint/_transcript.peer_sender), no process start. A standing session: the target is the session id of a row of
  a live hat lease on origin of the payload's cwd, as the checkout last fetched it (own_session.lease_roster_rows, one
  local `git for-each-ref`, never a fetch). That read starts only for a target shaped like a session id, after the
  reply check fails, and only when the payload has a cwd. Any other send, or a read that fails, goes on to the judge.
- The wording judge reads every other send, by wording only (WORDING_PROMPT), and only leaves a note (owner, 23:58 CST
  Dec 12, 2026: of 50 refusals in 7.3 days, 4 were real and 5 were false alarms on `Act:` lane instructions). A finding
  writes one guard.log line (decision noted) and prints one note the session reads, as the reply judge does (decision
  reply-judge-samples-never-refuses); the send goes through. There is no busy judge and no session-board read: a
  receiver's state no longer decides a send.
The model call goes through decision_watch.invoke_model, the one model caller.

A refusal (the past-ruling check, or limits that cannot be read) goes through guard_core.refuse(), the one home of the
override check and the guard.log line. Fail open. Any judge error allows, with one stderr line. A refusal: one
PreToolUse deny JSON, exit 0. A wording note: one PreToolUse additionalContext JSON, exit 0.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
try:
    import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py)
except ImportError:  # a hook never dies for a missing helper (it lands a moment after the hook in an install)
    _nowindow = subprocess

OK_SHAPE = {"ok": (True, False)}
# THE TIME BUDGET. One deadline for the whole hook: the settings.json PreToolUse entry's "timeout", the
# command-hook-timeout row, less limits row BUSY_MARGIN_ROW, counted from the start of main(). The wording call is given
# a limit limits row WORDING_MARGIN_ROW shorter, and the join waits until the deadline, so a refusal prints before the
# app's cut. The row keeps its old name (busy) because limits.json and its readers name it.
RULINGS_TIMEOUT = 5  # one deadline for the whole past-ruling read (ref list, then one grep of about 150 small files)
BUSY_MARGIN_ROW = "judge-margin-send-busy"
WORDING_MARGIN_ROW = "judge-margin-send-wording"
RULE = "parallelism-no-mid-task-talk"
# The cite names the record, not the rule: the deny prefix already carries the rule id once.
RULE_CITE = "(decision haiku-prompt-hooks, the SendMessage wording judge holds a peer message to what changes its work)"
NOTE_CITE = "(decision haiku-prompt-hooks, the SendMessage wording judge only notes a message; it never refuses one)"
# A send the wording judge never reads. An agent's id is `a` and 16 hex digits (the folder name of its worktree is
# `agent-<id>`). A lane instruction opens with `Act:` on its first non-blank line.
AGENT_ID_TO = re.compile(r"a[0-9a-f]{16}")
ACT_MARKER = "Act:"
WORDING_PROMPT = (
    "Judge this SendMessage call: %s\nAnswer {\"ok\": true} at once for a resume, a status message, "
    "or an orchestrator instruction. Rule: parallelism-no-mid-task-talk (a lane messages a peer only "
    "when the branch must hear something that changes its work). Judge by wording only. Block only on a "
    "clear breach; when unsure answer {\"ok\": true}. Reply JSON only: {\"ok\": true} or {\"ok\": false, "
    "\"reason\": \"<rule id and the fix, one line>\"}."
)
# A wording note ends with where to send instead: it names the routes the rule allows.
GO_INSTEAD = ("Instead, reply to the session id in the `from` of the message you received, send to a standing session "
              "(its id is in the roster), or send to your parent.")
TRANSCRIPT_SCAN_MAX = 16 << 20  # bytes read from the end of the sender's transcript to find a peer message (a full miss reads in 20 to 85 ms)
PAST_RULE = "past-ruling"
PAST_RULE_CITE = "(decision question-form, a settled answer must not rest on a decision a later ruling replaced)"
RULINGS_PATH = "roadmap/rulings"
STORE_REFS = ("refs/heads/roadmap", "refs/remotes/origin/roadmap")  # local first; a stale local ref must not hide origin
REF_LINE = re.compile(r"^[^:]+:" + RULINGS_PATH + r"/([^:/]+)\.json:(.*)$")  # <ref>:<path>:<line>
REF_VALUE = re.compile(r'"ref":\s*("(?:[^"\\]|\\.)*")')  # a line may hold several refs
SETTLING = re.compile(r"\bsettled\b|\bno owner item\b|\balready (?:ruled|decided)\b|\bowner already decided\b", re.I)
NEGATED = re.compile(r"(?:\bnot|n['\u2019]t)\s+(?:yet\s+)?$", re.I)  # right before a settling phrase: it settles nothing
# A cited decision: `decisions/<slug>` (so also docs/decisions/<slug>.md), or `decision(s)` and a list of slugs
# (backticks ok). Any run of separators (comma, semicolon, slash, &, parentheses, "and", "or") joins two slugs, so
# an Oxford comma (", and") keeps the list going; a sentence end or a word with no hyphen ends it. The prose form
# needs a hyphen in the slug (every record slug has one), so "decision made" is no cite. A slug is read whole.
CITE_PATH = re.compile(r"\bdecisions/([\w-]+)", re.I)
CITE_SEP = r"(?:\s*(?:[,;/&()]|\band\b|\bor\b)\s*)"
CITE_WORD = re.compile(r"\bdecisions?\b:?\s*\(?\s*((?:`?\w+(?:-\w+)+`?" + CITE_SEP + r"*)+)", re.I)
SLUG = re.compile(r"\w+(?:-\w+)+")
# A stored ref, three shapes: `docs/decisions/<slug>.md[: "<sentence>"]`, `<slug>[: <sentence>]`, or prose that cites.
REF_PATH = re.compile(r"\s*(?:docs/)?decisions/([\w-]+)(?:\.md)?\s*(?::\s*(.*))?$", re.S)
REF_SLUG = re.compile(r"\s*([\w-]+)\s*(?::\s*(.*))?$", re.S)
KEY_MIN_LETTERS, KEY_NEEDED = 5, 2  # a sentence is "shared" when the reply holds this many of its key words
MESSAGE_MAX = 4000  # time-pinned-ok: our own clip on what the judge reads, no outsider sets it; the prompt rides stdin (decision_watch.invoke_model), so no argv cap; the clip bounds cost and latency only (a full miss reads in 20 to 85 ms)


READ_MARKS = (b"peer", b"user", b"SendMessage", b"send_message")  # a line with none of these is no record the scan reads


def peer_from(_transcript, rec):
    """(is a peer record, its sender) for one transcript record. A peer record is a top-level `origin` of kind peer, or a
    mid-turn attachment record whose `attachment.origin` is of kind peer and names the sender in `from`."""
    if _transcript._is_peer(rec.get("origin")):
        return True, _transcript.peer_sender(rec)
    attached = rec.get("attachment")
    origin = attached.get("origin") if isinstance(attached, dict) else None
    if rec.get("type") == "attachment" and _transcript._is_peer(origin):
        sender = origin.get("from")
        return True, sender if isinstance(sender, str) and sender else None
    return False, None


def reply_target(payload, to):
    """True when `to` is the sender of the most recent peer message record in the payload's own transcript and nothing
    since has answered or overtaken it: the send answers the message the session last received. An older peer message
    licenses nothing. A send of the session's own to `to`, or a newer human record, after that peer record means a
    further send is no reply. Read in process from the end of the file, no process start (lint/_transcript, the one
    home of what a peer record is). A missing or unreadable transcript, no transcript_path, or no peer record is False."""
    path = payload.get("transcript_path")
    if not isinstance(path, str) or not path:
        return False
    try:
        from guard_core import lint_dir
        lint = lint_dir()
        if lint not in sys.path:
            sys.path.insert(0, lint)
        import _transcript
        for line in _transcript._lines_backwards(path, limit=TRANSCRIPT_SCAN_MAX):
            if not any(mark in line for mark in READ_MARKS):
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if not isinstance(rec, dict):
                continue
            is_peer, sender = peer_from(_transcript, rec)
            if is_peer:
                return sender == to  # the latest peer record decides
            if _transcript.is_last_human(rec):
                return False  # a newer human record overtook the peer message
            if not rec.get("isSidechain") and any(to in _transcript.send_targets(use) for use in _transcript.tool_uses(rec)):
                return False  # the session already answered the peer message
    except Exception:
        pass
    return False


def standing_role_target(payload, to):
    """True when `to` is the send id of a live hat lease in the payload's cwd (own_session.lease_roster_rows). One local
    `git for-each-ref`, started only for a target shaped like a session id and only when the payload has a cwd. Any failure
    is False: the send goes on to the wording judge."""
    cwd = payload.get("cwd")
    try:
        import own_session
        if not (isinstance(cwd, str) and cwd and own_session._ROSTER_ID.fullmatch(to)):
            return False
        return any(sid == to for _role, _title, sid in own_session.lease_roster_rows(cwd))
    except Exception:
        return False


def build_wording_prompt(tool_input, message):
    if isinstance(message, str):
        shown = json.dumps({"tool_name": "SendMessage", "tool_input": dict(tool_input, message=message[:MESSAGE_MAX])},
                           ensure_ascii=False)
    else:  # a structured message: clip the whole call instead
        shown = json.dumps({"tool_name": "SendMessage", "tool_input": tool_input}, ensure_ascii=False)[:MESSAGE_MAX + 1000]
    return WORDING_PROMPT % shown


def ask(answers, key, prompt, log_as, timeout):
    """One wording-judge call into answers[key]: (verdict, error). Never raises."""
    try:
        import decision_watch
        answers[key] = decision_watch.invoke_model(prompt, shape=OK_SHAPE, row="sendmessage wording judge", log_as=log_as,
                                                   timeout=timeout)
    except Exception as exc:
        answers[key] = (None, "%s: %s" % (type(exc).__name__, exc))


def cites(text):
    """[(slug, end offset)] for each decision a text cites, in order of appearance."""
    found = [(m.group(1).lower(), m.end()) for m in CITE_PATH.finditer(text)]
    for m in CITE_WORD.finditer(text):
        found += [(slug.lower(), m.end()) for slug in SLUG.findall(m.group(1))]
    return sorted(found, key=lambda pair: pair[1])


def cited_decisions(text):
    """The decision slugs a text cites, in order, no repeats."""
    out = []
    for slug, _ in cites(text):
        if slug not in out:
            out.append(slug)
    return out


def settles(message):
    """True when the message holds a settling phrase that no `not` or `n't` right before it negates."""
    return any(not NEGATED.search(message[:m.start()]) for m in SETTLING.finditer(message))


def ref_decisions(ref):
    """[(slug, quoted sentence or "")] for one stored supersedes ref. Only a bare slug, `<slug>: <sentence>` or
    `docs/decisions/<slug>.md[: <sentence>]` may retire the whole decision (no key words in its sentence). Prose
    (as in `decision <slug> (owner ...): <sentence>`) takes the text after the cite, and a prose cite with no key
    words after it (as in `lint/x.py:36: '... per decision <slug>.'`) retires nothing."""
    for shape in (REF_PATH, REF_SLUG):
        match = shape.match(ref)
        if match:
            return [(match.group(1).lower(), (match.group(2) or "").strip().strip("\"'\u201c\u201d"))]
    prose = [(slug, ref[end:].strip(" :()-")) for slug, end in cites(ref)]
    return [(slug, sentence) for slug, sentence in prose if key_words(sentence, slug)]


def key_words(text, slug=""):
    """The words that make a sentence its own: lowercase, 5+ letters, no stop word (question_form.STOPWORDS), and
    none of the decision's own slug words, which every cite repeats."""
    import question_form
    own = question_form._words(slug.replace("-", " "))
    return {w for w in question_form._words(text) if len(w) >= KEY_MIN_LETTERS} - own


def read_rulings(root):
    """({ruling id: [(slug, sentence)]}, state) from the `"ref":` lines under roadmap/rulings of the local ref
    `roadmap` and of `origin/roadmap`, both read when both exist, through ONE `git grep`. A first `git for-each-ref`
    says which exist. state is "ok", "absent" (no repo, or neither ref) or "unreadable: <why>". The file stem is
    the ruling id. Never fetches. One deadline (RULINGS_TIMEOUT) covers both starts."""
    import question_form
    if question_form._git_root_of(root) is None:
        return {}, "absent"
    deadline = time.monotonic() + RULINGS_TIMEOUT
    env = dict(os.environ, LC_ALL="C")

    def git(*args):
        proc = _nowindow.run(["git", "-C", root, *args], stdin=subprocess.DEVNULL, capture_output=True,
                             timeout=max(0.1, deadline - time.monotonic()), env=env)
        return proc.returncode, proc.stdout.decode("utf-8", "replace"), proc.stderr.decode("utf-8", "replace")

    # The ref list is a separate start, because git grep cannot skip a ref that does not resolve.
    code, out, err = git("for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes/origin")
    if code:
        return {}, "unreadable: git for-each-ref exit %d: %s" % (code, " ".join(err.split())[:120])
    have = set(out.split())
    refs = [r for r in STORE_REFS if r in have]
    if not refs:
        return {}, "absent"
    code, out, err = git("grep", "-I", "--no-color", "-e", '"ref":', *refs, "--", RULINGS_PATH)
    # Exit 1 with no stderr is "no ref lines". Exit 1 with stderr is a blob git could not read.
    if code not in (0, 1) or err.strip():
        return {}, "unreadable: git grep exit %d: %s" % (code, " ".join(err.split())[:120])
    rulings = {}
    for line in out.splitlines():
        match = REF_LINE.match(line)
        if not match:
            return {}, "unreadable: odd git grep line"
        for value in REF_VALUE.findall(match.group(2)):
            try:
                rulings.setdefault(match.group(1), []).extend(ref_decisions(json.loads(value)))
            except ValueError:
                return {}, "unreadable: bad JSON in a ref of " + match.group(1)
    return rulings, "ok"


def past_ruling_hit(payload, message):
    """(decision slug, ruling id) of the first cited decision that a ruling supersedes, else None. A quoted
    sentence counts only when the message shares KEY_NEEDED of its key words; a whole-decision ref counts always.
    Runs a git read only for a settling message that cites a decision. Never raises: a store that cannot be read
    allows, with one stderr line."""
    if not isinstance(message, str) or not settles(message):
        return None
    cited = cited_decisions(message)
    if not cited:
        return None
    cwd = payload.get("cwd")
    if not isinstance(cwd, str) or not cwd:
        print("sendmessage past-ruling check: the rulings store was not read (the payload has no cwd)", file=sys.stderr)
        return None
    try:
        rulings, state = read_rulings(cwd)
        if state == "ok":
            for slug in cited:
                for rid, entries in sorted(rulings.items()):
                    for ref_slug, sentence in entries:
                        if ref_slug != slug:
                            continue
                        keys = key_words(sentence, slug)
                        if not keys or len(keys & key_words(message, slug)) >= min(KEY_NEEDED, len(keys)):
                            return slug, rid
    except Exception as exc:
        state = "unreadable: %s" % type(exc).__name__
    if state.startswith("unreadable"):
        print("sendmessage past-ruling check failed open: the rulings store was %s" % state, file=sys.stderr)
    return None


def refuse(payload, to, reason, rule=RULE):
    """Refuse through guard_core.refuse(), which lets an owner override lift it. refuse() exits."""
    reason = reason.strip()
    if reason.startswith(rule):
        reason = reason[len(rule):].lstrip(" :-")
    reason = reason or "the receiver must hear only what changes its work."
    cite = PAST_RULE_CITE if rule == PAST_RULE else RULE_CITE
    text = reason + " " + cite  # the one text both the refuse() path and the fallback print carry
    try:
        import guard_core
        guard_core.set_log_session(payload.get("session_id"))
        guard_core.set_override_context(payload.get("session_id"), payload.get("agent_id"), hook="sendmessage_state.py")
        guard_core.set_override_veto(lambda: False)  # a SendMessage holds no act that no override lifts
        guard_core.refuse("SendMessage", "deny", rule, text, to)
    except Exception:  # no guard_core: no override can be read, so the refusal stands
        pass
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "deny",
                                             "permissionDecisionReason": rule + ": " + text}}))
    return 0


def note(payload, to, reason, verdict=None):
    """A wording finding: one guard.log line (decision noted; the model call's durations open the matched field,
    decision_watch.with_durations) and one note on stdout that the session reads. It refuses nothing and needs no
    override. Never raises."""
    reason = " ".join(reason.split())
    if reason.startswith(RULE):
        reason = reason[len(RULE):].lstrip(" :-")
    reason = reason or "the receiver must hear only what changes its work."
    if reason[-1] not in ".!?":
        reason += "."
    try:
        import guard_core
        from decision_watch import with_durations
        guard_core.set_log_session(payload.get("session_id"))
        guard_core.record("SendMessage", "noted", RULE, with_durations(verdict, to))
    except Exception:
        pass
    text = "%s: this message was sent; note: %s %s %s" % (RULE, reason, GO_INSTEAD, NOTE_CITE)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}}))
    return 0


def skips_wording(to, message):
    """True for a send the wording judge never reads: to an agent's id, or with `Act:` opening the message's first
    non-blank line (a lane instruction)."""
    if isinstance(to, str) and AGENT_ID_TO.fullmatch(to.strip()):
        return True
    if isinstance(message, str):
        first = next((line.strip() for line in message.splitlines() if line.strip()), "")
        return first.startswith(ACT_MARKER)
    return False


def main():
    started = time.monotonic()
    try:
        payload = json.load(sys.stdin)
        tool_input = payload.get("tool_input") or {}
        to, message = tool_input.get("to"), tool_input.get("message")
    except Exception as exc:
        print("sendmessage state judge failed open: %s" % " ".join(("%s: %s" % (type(exc).__name__, exc)).split()),
              file=sys.stderr)
        return 0
    hit = past_ruling_hit(payload, message)
    if hit:
        slug, rid = hit
        return refuse(payload, to if isinstance(to, str) else "",
                      "decision %s is superseded by ruling %s. Re-check the later ruling before you settle this; "
                      "an owner override lifts this refusal." % (slug, rid), PAST_RULE)
    try:
        import limits  # the one home of the judge's time left
        wording_margin = limits.limit(WORDING_MARGIN_ROW)
        if limits.hook_budget(BUSY_MARGIN_ROW) is None:
            raise ValueError("the row %s or the command-hook-timeout row cannot be read" % BUSY_MARGIN_ROW)
    except Exception as exc:  # no limits, no deadline the judges can answer by: the send is held, never passed unjudged
        print("sendmessage state judge cannot read its limits: %s" % " ".join(("%s: %s" % (type(exc).__name__, exc)).split()),
              file=sys.stderr)
        return refuse(payload, to if isinstance(to, str) else "",
                      "the judges' time limits (hooks/limits.json) could not be read, so this message cannot be judged. "
                      "Fix the limits file, then send it again; an owner override lifts this refusal.")
    # A reply, a send to a standing session, a send to an agent's id and an `Act:` message pass with no judge call. The
    # past-ruling check and the limits check ran first, so unreadable limits still hold every send.
    if skips_wording(to, message):
        return 0
    if isinstance(to, str) and to.strip() and (reply_target(payload, to) or standing_role_target(payload, to)):
        return 0
    log_as = ("SendMessage", payload.get("session_id"))

    def left():  # seconds to the deadline: the row less the busy margin, from the start of main()
        return limits.judge_seconds_left(BUSY_MARGIN_ROW, started, time.monotonic)

    answers = {}
    wording = threading.Thread(target=ask, daemon=True, args=(answers, "wording", build_wording_prompt(tool_input, message)),
                               kwargs={"log_as": log_as, "timeout": max(0.0, left() - wording_margin)})
    wording.start()
    wording.join(left())
    if "wording" not in answers:  # the join ran out: the call counts as a timeout and writes its judge-call line
        try:
            import decision_watch
            decision_watch.judge_gave_up()
        except Exception as exc:  # the call is counted only when the module loads; the send still passes
            print("sendmessage judge timeout not counted: %s" % type(exc).__name__, file=sys.stderr)
    answers.setdefault("wording", (None, "the wording call did not return"))
    verdict, error = answers["wording"]
    if error:
        print("sendmessage wording judge failed open: %s" % " ".join(error.split()), file=sys.stderr)
        try:
            import decision_watch
            decision_watch.emit_judge_alert()
        except Exception as exc:  # the alert is extra: a hook that cannot show it still passes the send
            print("sendmessage judge alert not shown: %s" % type(exc).__name__, file=sys.stderr)
    elif verdict.get("ok") is False:
        reason = verdict.get("reason")
        return note(payload, to if isinstance(to, str) else "", reason if isinstance(reason, str) else "", verdict)
    return 0


if __name__ == "__main__":
    sys.exit(main())
