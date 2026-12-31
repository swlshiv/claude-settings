#!/usr/bin/env python3
"""The session-state writer (decision session-state-ref): one git ref per session, refs/heads/state/<id> in
MAILBOX_REPO, a chain of commits with an empty tree. A commit message is `state <id>` and one line of JSON.

Callers: hooks/local_time.py at a turn start, hooks/stall_watch.py at each Stop it does not block, and this file as
the StopFailure and Interrupt hook. An agent, a `claude -p` run and an unset MAILBOX_REPO write nothing.

The hook reads the title and stamps `at`, then starts this file detached (`--write`), so no prompt and no stop waits
on the network. The detached writer applies the States rules to the tip its commit will sit on. Each of its git
calls stops on a hang (decision hang-stop). A failure writes nothing and exits 0. No log and no file is written; the
cache is the mailbox's. The cost per save is in the decision.

With SESSION_STATE_WAIT set, the hook waits for the writer to end. Only a test run sets it (lint/_test_temp.py): a
writer that outlives its hook holds and writes the case's temp folder while the case removes it.

Modes:
- StopFailure: saves `failed` with the error's type, unless the session is `waiting`.
- Interrupt: saves `stopped`, unless the session is `waiting`.
"""
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import _nowindow  # noqa: E402  the one home of a detached start
import mail  # noqa: E402  the one home of the mailbox's git plumbing
import title_status  # noqa: E402  the one home of the title codes

REF_PREFIX = "refs/heads/state/"
WRITE_FLAG = "--write"
WAIT_VAR = "SESSION_STATE_WAIT"
NO_CHECKOUT = "no-checkout"
TURN, STOP, FAIL, INTERRUPT = "turn", "stop", "fail", "interrupt"
EVENTS = {"StopFailure": FAIL, "Interrupt": INTERRUPT}
NO_REMOTE_REF = "couldn't find remote ref"  # git's words, read under LC_ALL=C


def parse(message):
    """The record of a state commit's message, or None."""
    lines = message.splitlines()
    try:
        record = json.loads(lines[1])
    except (IndexError, ValueError):
        return None
    return record if isinstance(record, dict) else None


def instant(text):
    """The aware time of an ISO 8601 stamp, or None."""
    try:
        moment = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else None


def save(hook, event, typed=False, busy=None, reason=None):
    """The hook's half: gather the facts and start the detached writer. `busy` is called only when this session
    writes, and answers whether an agent or workflow of it still runs."""
    import override  # here: its load is only owed by a session that saves
    import own_session
    env = os.environ
    if hook.get("agent_id") or env.get(override.UNATTENDED_ENV) == override.UNATTENDED or not env.get("MAILBOX_REPO"):
        return
    cli = hook.get("session_id")
    sid = own_session.own_body_id() or ("local_%s" % cli if cli else None)
    if not sid or not mail.safe(sid):
        return
    title = title_status.applied_title(hook.get("transcript_path")) or ""
    cwd = hook.get("cwd")
    record = {"id": sid, "host": mail.host_slug(), "repo": (mail.page_addr(cwd) if cwd else None) or NO_CHECKOUT,
              "title": title, "code": title_status.code_of(title)[0],
              "at": datetime.now(timezone.utc).isoformat(timespec="milliseconds")}
    note = {"event": event, "typed": bool(typed), "busy": bool(busy and busy()), "reason": reason, "record": record}
    writer = _nowindow.spawn_detached([sys.executable, os.path.realpath(__file__), WRITE_FLAG, json.dumps(note)],
                                      cwd=os.path.expanduser("~"))
    if writer and env.get(WAIT_VAR):
        writer.wait()


def rules(note, last):
    """(state, why) by the decision's States rules over the last saved state `last`, or None to save nothing."""
    event, code = note["event"], note["record"]["code"]
    words = title_status.CODE_WORDS.get(code, "")
    if event == STOP and code in title_status.OWNER_CLEARS:
        return "waiting", words
    if event == FAIL:
        return None if last == "waiting" else ("failed", "failed: %s" % (note.get("reason") or "no reason given"))
    if event == TURN:
        return None if last == "waiting" and not note["typed"] else ("working", "")
    if event == INTERRUPT:
        return None if last == "waiting" else ("stopped", "interrupted")
    if note["busy"]:
        return "working", "an agent or workflow of this session still runs"
    return {"rev": "review", "fin": "done"}.get(code, "stopped"), words


def record_after(note, last):
    """The record to save on top of the record `last` (None: no readable one), or None. A `last` newer than this
    note keeps its place."""
    theirs, ours = instant((last or {}).get("at")), instant(note["record"]["at"])
    if theirs and ours and theirs > ours:
        return None
    ruled = rules(note, (last or {}).get("state"))
    if ruled is None:
        return None
    state, why = ruled
    facts = note["record"]
    since = last.get("since") if last and last.get("state") == state else None
    return dict(facts, state=state, why=why, since=since or facts["at"])


def _local(env, cache, ref):
    """(sha, record) of the cache's tip of `ref`, (None, None) when it holds none."""
    code, out, _ = mail.git(["log", "-1", "--format=%H%n%B", ref, "--"], env, cache)
    if code:
        return None, None
    sha, _, message = out.partition("\n")
    return sha, parse(message)


def _fetched(env, cache, ref):
    """_local after a fetch of `ref`, (None, None) when the remote holds no such ref. Any other failure raises."""
    try:
        mail.must(["fetch", "--quiet", "--no-tags", env["MAILBOX_REPO"], "+%s:%s" % (ref, ref)], env, cache)
    except mail.MailError as error:
        if NO_REMOTE_REF not in str(error):
            raise
        return None, None
    return _local(env, cache, ref)


def write(note, env):
    """The detached half: commit on the tip and push. A rejected push reads the remote tip once and tries once
    more."""
    import lease  # the one home of the git identity for a commit of this kind
    env = dict(env, LC_ALL="C")
    cache = mail.cache_path(env)
    mail.ensure_cache(cache)
    sid = note["record"]["id"]
    ref = REF_PREFIX + sid
    tip, last = _local(env, cache, ref)
    fetched = tip is None
    if fetched:
        tip, last = _fetched(env, cache, ref)
    record = record_after(note, last)
    if record is None and not fetched:  # "save nothing" is decided on the remote tip, never on a stale cache
        tip, last = _fetched(env, cache, ref)
        record = record_after(note, last)
    if record is None:
        return
    tree = mail.must(["mktree"], env, cache, input_text="").strip()

    def commit(parent, body):
        args = [*lease.GIT_IDENT, "commit-tree", tree, "-F", "-"] + (["-p", parent] if parent else [])
        return mail.must(args, env, cache, input_text="state %s\n%s\n" % (sid, json.dumps(body))).strip()

    sha = commit(tip, record)
    if not mail.push(env, sha, ref, expect=tip or ""):
        tip, last = _fetched(env, cache, ref)
        record = record_after(note, last)
        if record is None:
            return
        sha = commit(tip, record)
        if not mail.push(env, sha, ref, expect=tip or ""):
            return
    mail.git(["update-ref", ref, sha], env, cache)  # a push by URL moves no tracking ref


def main(argv):
    try:
        if argv[:1] == [WRITE_FLAG]:
            write(json.loads(argv[1]), os.environ)
            return 0
        hook = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        event = EVENTS.get(hook.get("hook_event_name"))
        if event:
            save(hook, event, reason=hook.get("error"))
    except Exception as error:  # a hook never fails the turn
        print("session_state: %s" % error, file=sys.stderr)
    return 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
