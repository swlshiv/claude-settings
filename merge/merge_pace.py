"""The pace family of merge.py (decision merge-split-by-family): the four pace numbers of a merge, printed after it lands (decision pace-numbers-reader).
It reads merge.py's names through `_m`, which load_family sets, and binds no name merge.py keeps: each module it needs is read as `_m.<name>`,
or imported inside the function that needs it. merge.py rebinds each name this file binds (`pace_<name> = _pc.pace_<name>`).

The rule `reports-batch-pace-numbers` asks each after-merge report for four numbers over the window from the first lane commit to
the merge. The numbers are plain reads of git, the session transcript and guard.log, so the merge tool reads them here and prints
them, and the session copies the lines into its report. A number that cannot be read prints `unknown: <reason>`, the one form of
unknown the rule allows.

- The window starts at the committer time of the first commit in `plan_base..sha` (the lane's own commits: a merge of main brings
  in nothing that is not already under `plan_base`), and ends at the committer time of the merge commit.
- Numbers two and three: lint/pace_numbers.py over the session transcript. The session is `CLAUDE_CODE_SESSION_ID` (hooks/proc_env.py
  TAG_NAME), the transcript its one chat file (hooks/override.py transcript_for).
- Number four: the load-brake rows of guard.log in the window (lint/guard_log_report.py window); `n/a (cloud)` in a cloud session.

Cost per landed merge: two local git reads through merge.git (which stops a hung git), one read of the transcript and one of guard.log,
all in the merge tool's own process. No other process starts, no file is written, and nothing runs at any other time.
merge.py puts hooks/ and lint/ on sys.path before it loads this file.
"""

_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

PACE_BRAKE_ROWS_SHOWN = 5  # readings listed after the count; the rest are counted only
PACE_PREFIX = "pace: "


def pace_git_time(root, *args):
    """(aware datetime, None) of the first line `git log --format=%cI <args>` prints, or (None, why). merge.git stops a hung git."""
    code, out = _m.git(root, "log", "--format=%cI", *args)
    lines = [x for x in (out or "").splitlines() if x.strip()]
    if code or not lines:
        return None, "git log %s read nothing" % " ".join(args)
    try:
        return _m.datetime.datetime.fromisoformat(lines[0].strip()), None
    except ValueError:
        return None, "git printed a time that is not ISO 8601: %s" % lines[0].strip()[:40]


def pace_merged_at(text):
    """GitHub's `merged_at` (ISO 8601, a trailing Z is UTC) as an aware datetime, or None when it is absent or not a time."""
    if not isinstance(text, str) or not text.strip():
        return None
    text = text.strip()
    try:
        moment = _m.datetime.datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith("Z") else text)
    except ValueError:
        return None
    return moment if moment.tzinfo else None


def pace_window(root, commit, sha, plan_base, merged_at=None):
    """(start, end, None) for the merge's window, or (None, None, why). The end is GitHub's `merged_at` when it reads: a merge
    queue builds its commit at enqueue, so that commit's time is early. Else it is the merge commit's committer time."""
    if not plan_base:
        return None, None, "the base tip before the merge is not known, so the first lane commit cannot be read"
    first, why = pace_git_time(root, "--reverse", "%s..%s" % (plan_base, sha))
    if first is None:
        return None, None, why
    end = pace_merged_at(merged_at)
    if end is not None:
        return first, end, None
    end, why = pace_git_time(root, "-1", commit)
    if end is None:
        return None, None, why
    return first, end, None


def pace_duration_text(seconds):
    minutes = max(0, int(seconds // 60))
    days, rest = divmod(minutes, 1440)
    hours, mins = divmod(rest, 60)
    parts = (["%d d" % days] if days else []) + (["%d h" % hours] if days or hours else []) + ["%d min" % mins]
    return " ".join(parts)


def pace_transcript_path(env):
    """(path, None) for this session's transcript, or (None, why)."""
    from proc_env import TAG_NAME  # hooks/proc_env.py: the one home of the session id variable name
    sid = env.get(TAG_NAME, "")
    if not sid:
        return None, "%s is not set, so this run has no session transcript" % TAG_NAME
    import override  # hooks/override.py: the strict reader of a chat file by its id
    path = override.transcript_for(sid)
    if not path:
        return None, "no single transcript file for session %s" % sid
    return path, None


def pace_agent_lines(path, start, end):
    """pace_numbers' two lines over the window, or its one `unknown:` line."""
    import local_time  # hooks/local_time.py: the one home of the Central clock
    import pace_numbers  # lint/pace_numbers.py
    buf = _m.io.StringIO()
    with _m.contextlib.redirect_stdout(buf):
        pace_numbers.main(["--transcript", path, "--between", local_time.central_iso(start), local_time.central_iso(end)])
    return [x for x in buf.getvalue().splitlines() if x.strip()]


def pace_brake_line(start, end, log=None):
    """Number four: the load-brake refusals in the window, with their readings."""
    import local_time  # hooks/local_time.py
    import guard_log_report as glr  # lint/guard_log_report.py
    if glr.is_cloud():
        return "load-brake refusals: n/a (cloud)"
    if log is None:
        home = _m.os.environ.get("CLAUDE_CONFIG_DIR") or _m.os.path.join(_m.os.path.expanduser("~"), ".claude")
        log = _m.os.path.join(home, "guard.log")
    try:
        with open(log, encoding="utf-8", errors="replace") as handle:
            rows, old = glr.window(handle, start, end, glr.BRAKE_RULE)
    except OSError as e:
        return "load-brake refusals: unknown: guard.log cannot be read (%s)" % (e.strerror or type(e).__name__)
    rows = [r for r in rows if r.decision in glr.REFUSALS]
    text = "load-brake refusals: %d" % len(rows)
    if rows:
        shown = ["%s %s" % (local_time.central_hhmm(r.at), r.matched) for r in rows[:PACE_BRAKE_ROWS_SHOWN]]
        more = len(rows) - len(shown)
        text += " (%s%s)" % ("; ".join(shown), "; %d more" % more if more else "")
    if old:
        text += " (plus %d old guard.log lines with no zone that could fall inside)" % old
    return text


def pace_lines(root, commit, sha, plan_base, env=None, merged_at=None):
    """The four pace lines for a merge landed as `commit` from head `sha`, each starting PACE_PREFIX. `merged_at` is GitHub's
    merge time of the pull request, when the PR read has it. Never raises."""
    env = _m.os.environ if env is None else env
    try:
        import local_time  # hooks/local_time.py
        start, end, why = pace_window(root, commit, sha, plan_base, merged_at)
        if why:
            return [PACE_PREFIX + "unknown: %s (all four numbers need the window)" % why]
        out = [PACE_PREFIX + "wall-clock: %s, from the first lane commit (%s) to the merge (%s)"
               % (pace_duration_text((end - start).total_seconds()), local_time.central_full(start), local_time.central_full(end))]
        path, why = pace_transcript_path(env)
        out += [PACE_PREFIX + x for x in (pace_agent_lines(path, start, end) if path else ["unknown: %s" % why])]
        out.append(PACE_PREFIX + pace_brake_line(start, end))
        return out
    except (Exception, SystemExit) as e:  # noqa: BLE001  the merge has landed: a reader fault (argparse exits too) prints one unknown line, never a traceback
        return [PACE_PREFIX + "unknown: the pace reader failed (%s: %s)" % (type(e).__name__, str(e)[:120])]
