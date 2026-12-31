#!/usr/bin/env python3
"""Claude Code hook: get the session's handoff ready before compaction.

Modes:
- PreCompact: Before compaction, builds a digest of the session's user and assistant
  text and records the outcome in the session's handoff state. Never refuses compaction.
- --nudge: At Stop, refuses once each time the context size passes a new checkpoint, and
  tells the session to rewrite its handoff. Silent on stop_hook_active or an error.
- --reorient: At SessionStart after compact, clear or fork, tells the session to rewrite
  its handoff from the digest. After clear or fork, it also names the handoff of the prior
  session for the same project.
- --audit-brief: Prints the brief of the handoff audit (prompt step 3) with the session's transcript path,
  its compaction boundaries and its handoff path filled in. The session comes from stdin JSON, or from
  `--handoff <path>`. PreCompact also stores the handoff's `#N` and `fb-` ids in the state file, the baseline
  that reread_check --stop judges the rewritten handoff against. It stores the handoff's text there too, and the
  lines that text dropped at its last change between compactions, with the lines that handoff writes removed
  (record_cuts), which the audit brief points at until an audit has replied.
- --session-end: At SessionEnd with reason clear, writes a pointer file that holds the old
  session id and the project folder, so the next session can find the old handoff.

Spec: docs/decisions/precompact-handoff.md. Three modes, one file. No mode calls a model:
the owner rejected a `claude -p` child, since it needs its own command-line login, and
the desktop app has none.

  PreCompact (stdin: session_id, transcript_path, cwd) -- builds a digest of the
  transcript's user/assistant text, writes it to ~/.claude/state/handoff/<session_id>.digest.md,
  and records the outcome in ~/.claude/state/handoff/<session_id>.json (digest path, repo top
  level, ok or failed, time, the handoff's text, and its dropped lines). With a handoff file, the digest runs from that file's last
  rewrite (its mtime), capped at 200,000 characters; with none, it is the last 60,000
  characters. A "## Refused acts" section ends it: the first line (200 characters at most) of
  the newest 50 refused tool results in that span, oldest first. Cost: no extra file read, no
  process start, no file written beyond the digest and the state. It reads the session's cut file
  (cuts_path), which a handoff write that removes a line writes, or inherit_handoff's copy after
  clear or fork, and removes it once the state holds its lines. The Claude config file (~/.claude.json) is read at each Stop only.

  SessionStart --reorient (stdin: session_id) -- reads that state and prints a short
  message: follow the installed prompt file, rewrite the session's own handoff at
  ~/.claude/handoffs/<session_id>.md, then use the digest (or, with no usable
  digest, the compaction summary and the prior handoff alone).

  Stop --nudge (stdin: session_id, transcript_path, stop_hook_active) -- reads the last
  main-chain, non-synthetic assistant entry's usage, if above 0 (input + cache_creation +
  cache_read tokens) as the context size. Overhead = the smallest such entry's size. Messages
  = size - overhead, at least 0 (a proxy: record hook-inputs-carry-token-counts). Bucket =
  index of the highest checkpoint that messages reached, -1 below the first, and -1 when
  messages is 0 (checkpoints(compact_threshold(limit) - overhead): 200k, +150k while below
  the top, then the top = room - margin; limit = window_limit(model of the last such entry): env
  CLAUDE_CODE_AUTO_COMPACT_WINDOW (a count, or a k/m suffix such as 200k, 1.5m; a positive value
  is clamped to 100,000..1,000,000), then modelSettings.<model>.autoCompactWindow, then
  autoCompactWindow in <config dir>/settings.json (each an int in 100,000..1,000,000), default
  500,000). compact_threshold follows
  Claude Code's own compaction trigger: min(E - round(E * f), E - 13k), E = limit - 20k, and f =
  summary_fraction(limit), the summary buffer fraction in the flags Claude Code caches in
  $CLAUDE_CONFIG_DIR/.claude.json (else ~/.claude.json): the tengu_amber_moleskin table, then
  tengu_amber_rokovoko, then 0.2 (408k on 500k with 0.15).
  CLAUDE_AUTOCOMPACT_PCT_OVERRIDE (its leading number p, 0 < p <= 100) can lower it in every session and window.
  Cloud sessions set it per session, read live at each Stop (92 gives 441,600 on 500k; 80 gives 384,000).
  The hook cannot read the session's live state, so it reads the same cached flag. The last
  checkpoint is at size = threshold - margin, margin = min(50k, room // 2), so it always sits
  below the live threshold. The bucket lives in
  ~/.claude/state/handoff/<session_id>.nudge.json as {"bucket": N}. A higher bucket
  than stored prints {"decision": "block", "reason": ...}: rewrite the handoff per the
  prompt file's step 4. A lower bucket (after compaction) is stored silently. Nothing
  prints when stop_hook_active is true or on any error. Cost: one extra small JSON file read
  (~/.claude.json) at each Stop; no process start, no file written.
  The same Stop also checks the handoff's sections: when the session's handoff exists and
  missing_sections() finds a required section absent, it blocks once per handoff mtime, naming the
  missing ones, and keeps that mtime as "sections_mtime" in the same <session_id>.nudge.json (no new
  file). Silent when the handoff is absent or complete. Cost: one small read of the prompt file and of
  the handoff at each Stop; no new log, hook, file or process start. Spec: docs/decisions/precompact-handoff.md,
  item 14.

  The required sections are the names on the marker line `<!-- handoff-sections: A | B | ... -->` in
  step 4 of the installed prompt file, read at run time by missing_sections(); no code holds the list.
  A prompt or marker that cannot be read gives none, so the check fails open. hooks/guard.py calls
  missing_sections() to refuse a write to a handoff that drops one (rule handoff-sections).

  SessionEnd --session-end (stdin: session_id, reason, cwd) -- reason `clear` writes
  one pointer file, ~/.claude/state/handoff/pointers/<session_id>.json, holding the old
  session id and the project dir. Any other reason writes nothing.

  SessionStart --reorient with source `clear` or `fork` -- clear: names the handoff of the
  newest pointer for the same project dir (none when that session has no handoff); with no
  pointer, the newest handoff recorded for that dir. fork: names the handoff of the parent session, read
  by fork_parent() from the starting process's `--resume` flag; no folder guess. With nothing to name, says
  "no handoff". It copies that handoff to the new session's own path with inherit_handoff (the command
  `bin/handoff-inherit <old_session_id>` does the same by hand, item 19) and names both; with no session id
  it prints that command instead. Every reorient then sweeps
  unusable pointers and stale .dir, .reread, .audit, .rewrite, .gone and .checkpoint records (sweep()).
  Spec: docs/decisions/precompact-handoff.md, item 8.

Compaction check (no mode; hooks/daily_note.py calls it at SessionStart): cc_version_check()
reads the Claude Code binary at env CLAUDE_CODE_EXECPATH, else `claude` on env PATH through its link,
in-process, once per new binary (path, size, mtime; one cache entry per path), by anchor strings (setting keys, env names, a flag name, never minified names).
cc_facts() gives each fact or "unknown"; the facts are cached in <config dir>/cc-behavior.json and
compared with hooks/cc_compaction_baseline.json. A changed fact prints one line, for the
session to name under Input Needed. Starts no process. Spec: docs/decisions/precompact-handoff.md,
item 12.

Never exits 2 and never refuses compaction: every failure is caught, logged to stderr,
and the hook still exits 0 (case_precompact_error_is_ok_false).
"""
import copy
import datetime
import json
import math
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
try:
    from shared_names import config_dir  # noqa: E402  the one home of the config dir
except ImportError:  # a copy by need: the hook lands before its sibling in an install, and must still build its digest
    def _config_dir_fallback():
        return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    config_dir = _config_dir_fallback
try:
    from shared_names import SHELL_TOOLS  # the one home of the shell tool names
except ImportError:  # the same copy by need
    SHELL_TOOLS = ("Bash", "PowerShell")

# This script's own file name, the one home of it. reread_check builds the audit helper's command from it.
SCRIPT_NAME = "swlshiv_precompaction.py"
DIGEST_CAP = 60_000
# With a handoff, the digest runs from its last rewrite, so it needs room for all of that span.
DIGEST_SINCE_CAP = 200_000
REFUSED_MAX_LINES = 50
REFUSED_MAX_CHARS = 200
# A .dir, .reread, .audit, .rewrite, .gone or .checkpoint record this old has no live session: Claude Code deletes a transcript after
# cleanupPeriodDays (default 30), so no session that old can resume. The record sets no value. A paused .audit stays: no path ends it.
STALE_AGE = 30 * 86400
NUDGE_FLOOR = 200_000
NUDGE_STEP = 150_000
NUDGE_MARGIN = 50_000
# Claude Code's effective window is window minus 20,000 (the reserve for the summary's output).
# Auto-compact fires at the effective window minus a summary buffer of fraction f of it, and never
# above the effective window minus 13,000. summary_fraction reads f from the flags Claude Code
# caches. CLAUDE_AUTOCOMPACT_PCT_OVERRIDE can lower it in every session and window.
OUTPUT_RESERVE = 20_000
BUFFER_FLOOR = 13_000
DEFAULT_SUMMARY_FRACTION = 0.2
DEFAULT_WINDOW = 500_000
# The source kinds of a handoff premise, strongest first. docs/decisions/premise-format.md says what
# each means and lists the same names; case_premise_kinds_one_home keeps the two equal.
PREMISE_KINDS = ("ruling", "measured", "read", "notes", "assumed")
# The required sections are named once, in the prompt file's step 4 marker line (SECTIONS_MARKER). No code
# copies that list: the premises section is the marker name that holds the word "premises".
SECTIONS_MARKER = re.compile(r"<!--[ \t]*handoff-sections:[ \t]*(.*?)[ \t]*-->")


def section_heading(name_rx):
    """The one heading matcher: a `#` or `##` heading line that starts with the name, which may carry the
    prompt's step number first (`## 2. `) and may be followed by text. `N)` is no step number."""
    return re.compile(r"^#{1,2}[ \t]+(?:\d+\.[ \t]+)?(?:%s)(?!\w)" % name_rx, re.I | re.M)


_PREMISE_LINE = re.compile(r"^[ \t]*[-*][ \t]+(P\d+)\b(?:[ \t]*\[([^\]\n]*)\])?", re.M)


def digest_path(session_id):
    return os.path.join(config_dir(), "state", "handoff", "%s.digest.md" % session_id)


def state_path(session_id):
    return os.path.join(config_dir(), "state", "handoff", "%s.json" % session_id)


def handoff_path(session_id):
    """The session's own handoff: per session and outside git, so concurrent sessions on
    their own branches never collide on it, and outside Temp, so temp cleanup never
    reaches it (docs/decisions/precompact-handoff.md). It lives in <config_dir>/handoffs/, not
    the frozen state dir, so a session can write it. The digest, .json and .nudge.json
    stay in state/handoff/."""
    return os.path.join(config_dir(), "handoffs", "%s.md" % session_id)


def ensure_handoff_dir(session_id):
    """Create <config_dir>/handoffs/ so the session can write its handoff. Creates only;
    never touches files in it. A failure never refuses."""
    try:
        os.makedirs(os.path.dirname(handoff_path(session_id)), exist_ok=True)
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: could not create handoffs dir: %s\n" % e)


SESSION_ID_RX = re.compile(r"[A-Za-z0-9_-]+")


def strip_premise_checks(text):
    """`text` with the `Checked` stamp of each premise line cut off: the line's text from its last `Checked` or
    `Re-checked` word to its end, and the space before it. A line with no stamp, and every other line, stay as they
    are. The cut is the span premise_stamps reads, so stamp_changes('', result) equals stamp_changes('', text)."""
    head = _premises_head().search(text)
    if not head:
        return text
    for _pid, _kind, line in _premise_lines(text):
        words = list(_CHECKED_WORD.finditer(line))
        at = text.find(line, head.end())
        if words and at >= 0:
            text = text[:at] + line[:words[-1].start()].rstrip(" \t") + text[at + len(line):]
    return text


def inherit_handoff(old_id, new_id, now=None):
    """The one home of `handoff-inherit`: copy session `old_id`'s handoff to session `new_id`'s path, add one
    `Inherited` line to the copy naming both ids and the time, and drop the `Checked` stamp of each premise line
    (strip_premise_checks), so the new session's rewrite needs the read evidence an empty before-file needs. The copy
    takes the old file's mtime; the old file is never touched (its mtime starts that session's digest span). The
    files stay separate: Claude Code's Write and Edit refuse a symlink path, and Write replaces a hard link with a
    new file, so no link lets two sessions write one handoff (docs/decisions/precompact-handoff.md, item 19).
    Returns (ok, text). Refuses, and leaves every file as it was,
    on a bad id, the same id twice, a missing old handoff, or any entry already at the new path (a real file
    or a dangling link). Never raises."""
    if not (SESSION_ID_RX.fullmatch(old_id or "") and SESSION_ID_RX.fullmatch(new_id or "")):
        return False, "a session id holds only letters, digits, '-' and '_'"
    if old_id == new_id:
        return False, "the old and new session ids are the same"
    old, mine = handoff_path(old_id), handoff_path(new_id)
    if not os.path.isfile(old):
        return False, "no handoff for session %s at %s" % (old_id, old)
    if os.path.lexists(mine):
        return False, "%s already exists; it is left as it is" % mine
    try:
        import local_time
        stamp = local_time.central_full(now if now is not None else local_time.clock())
        source_stat = os.stat(old)
        with open(old, "rb") as f:
            data = f.read()
        data = strip_premise_checks(data.decode("utf-8", "surrogateescape")).encode("utf-8", "surrogateescape")
        line = ("Inherited %s: this handoff began as a copy of the handoff of session %s. Session %s owns "
                "this file; session %s keeps its own.\n" % (stamp, old_id, new_id, old_id))
        data += (b"" if data.endswith(b"\n") or not data else b"\n") + line.encode("utf-8")
        ensure_handoff_dir(new_id)
        try:
            with open(mine, "xb") as f:  # "x": never clobbers a file made since the check above
                f.write(data)
        except FileExistsError:
            return False, "%s already exists; it is left as it is" % mine
        except Exception:
            _remove(mine)
            raise
        try:
            os.utime(mine, ns=(source_stat.st_atime_ns, source_stat.st_mtime_ns))
        except OSError:
            pass  # the copy keeps its own mtime: only the digest span start is off
    except Exception as e:
        return False, "could not copy the handoff: %s" % e
    try:   # a copy, never a move: the old session keeps its own cut file
        found = read_cuts(old_id)
        if found:
            rows = absent_cuts(found[0], data.decode("utf-8", "surrogateescape"))
            append_cuts(new_id, [row[:2] + (row[2:] or [old_id]) for row in rows], found[1])
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: could not copy the cut lines of %s: %s\n" % (old_id, e))
    return True, "%s is now a copy of %s" % (mine, old)


def run_inherit(argv, environ=None):
    """`handoff-inherit <old_session_id> [<new_session_id>]`: the new id defaults to env CLAUDE_CODE_SESSION_ID.
    Prints one line. Exit 0 copied, 1 refused, 2 usage."""
    env = os.environ if environ is None else environ
    ids = [a for a in argv if not a.startswith("-")]
    new_id = ids[1] if len(ids) > 1 else env.get("CLAUDE_CODE_SESSION_ID", "")
    if len(ids) not in (1, 2) or len(ids) != len(argv) or not new_id:
        sys.stderr.write("usage: handoff-inherit <old_session_id> [<new_session_id>]  (the new id defaults to "
                         "env CLAUDE_CODE_SESSION_ID)\n")
        return 2
    ok, text = inherit_handoff(ids[0], new_id)
    (sys.stdout if ok else sys.stderr).write("handoff-inherit: %s\n" % text)
    return 0 if ok else 1


def prompt_path():
    """The installed prompt file: ~/.claude/hooks/precompact_handoff_prompt.md, not this
    repo's own copy -- the reorient message must name the path the session actually
    reads, under CLAUDE_CONFIG_DIR, the way `claude-settings` installs hooks."""
    return os.path.join(config_dir(), "hooks", "precompact_handoff_prompt.md")


def _marker_names(path):
    """The section names on the marker line of the prompt file at `path`, in order. [] when the file
    cannot be read, is not UTF-8, or has no marker. Never raises."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            m = SECTIONS_MARKER.search(f.read())
    except Exception:  # OSError (missing, a directory), ValueError (not UTF-8)
        return []
    return [n.strip() for n in m.group(1).split("|") if n.strip()] if m else []


def required_sections():
    """The sections a handoff must hold, from the marker: the installed prompt's, or, when no installed
    prompt file exists, the copy beside this module (the installed one in an install, the repo's own in a
    checkout). The one reader of the marker: the section check and the premises name both call it. []
    when the prompt cannot be read: the check then fails open."""
    path = prompt_path()
    if not os.path.exists(path):
        path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "precompact_handoff_prompt.md")
    return _marker_names(path)


def premises_section(names=None):
    """The marker's name for the premises section (the one that holds the word "premises"), or None. `names` is
    required_sections()'s value, passed by a caller that has read the prompt already."""
    for name in required_sections() if names is None else names:
        if "premises" in name.lower():
            return name
    return None


def _premises_head(name=None):
    name = premises_section() if name is None else name
    return section_heading(re.escape(name) if name else r"(?:[A-Za-z]+[ \t]+)?premises")


def missing_sections(text, names=None):
    """The required sections that `text` lacks, in the marker's order. A section is present when a
    `#` or `##` heading line starts with its name (any case, text may follow). `names` is the list
    from `required_sections()`, passed by a caller that judges two texts so the prompt is read once.
    [] when the marker cannot be read. Never raises."""
    try:
        names = required_sections() if names is None else names
        if not names:
            return []
        text = text if isinstance(text, str) else ""
        return [n for n in names if not section_heading(re.escape(n)).search(text)]
    except Exception:
        return []


def _entry_time(entry):
    """The entry's timestamp as epoch seconds, or None when it has none or it is unreadable."""
    ts = entry.get("timestamp")
    if not isinstance(ts, str):
        return None
    try:
        when = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if when.tzinfo is None:
            when = when.replace(tzinfo=datetime.timezone.utc)
        return when.timestamp()
    except ValueError:
        return None


def _result_text(block):
    """The text of a tool_result block, whether its content is a string or a list of blocks."""
    content = block.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b["text"] for b in content
                         if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


# A refused act: a failed tool result whose first line says a hook or a permission turned it away:
# "<Event>:<Tool> hook error", the user's "doesn't want to proceed" / "tool use was rejected",
# "Permission to use <Tool> [with <x>] has been denied", "Permission to read|edit|write <path> has
# been denied", "Permission for this action|tool use|command has been|was denied", "was denied by
# the Claude Code auto mode classifier", "Refusing to run it", or a first line that starts
# "denied:" or "refused:". A plain failure ("Exit code 1", ECONNREFUSED, an OS "Permission
# denied") is not one.
_REFUSAL = re.compile(
    r"hook error|(?:doesn['\u2019]t|does not) want to proceed|tool use was rejected"
    r"|permission to use \S+(?: with .*?)? has been denied"
    r"|permission for this (?:action|tool use|command) (?:has been|was) denied"
    r"|permission to (?:read|edit|write) .+? has been denied"
    r"|was denied by the claude code auto mode classifier|refusing to run it"
    r"|^(?:denied|refused):", re.I)


def _refusal_line(block):
    """The first line of a refused tool result, cut to REFUSED_MAX_CHARS, else None."""
    if block.get("type") != "tool_result" or block.get("is_error") is not True:
        return None
    lines = _result_text(block).strip().splitlines()
    first = lines[0].strip() if lines else ""
    return first[:REFUSED_MAX_CHARS] if _REFUSAL.search(first) else None


def build_digest(transcript_path, since=None, cap=DIGEST_CAP):
    """User and assistant text, then a "## Refused acts" section. Tool results and thinking are
    dropped except refusals. With `since` (epoch seconds, the handoff's last rewrite), only entries
    from then on count and the text cap is DIGEST_SINCE_CAP; an entry with no readable time stays.
    Without it, the last `cap` characters (the tail: newest text matters most, see docs/decisions/
    precompact-handoff.md's "Known limits"). The section lists the first line of the newest
    REFUSED_MAX_LINES refusals, oldest first. Raises OSError when the transcript cannot be read, so
    the caller can tell "nothing to digest" from "an empty session"."""
    if since is not None and cap == DIGEST_CAP:
        cap = DIGEST_SINCE_CAP
    parts = []
    refused = []
    with open(transcript_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if not isinstance(entry, dict) or entry.get("type") not in ("user", "assistant"):
                continue
            if since is not None:
                when = _entry_time(entry)
                if when is not None and when < since:
                    continue
            content = (entry.get("message") or {}).get("content")
            if isinstance(content, str):
                parts.append(content)
                continue
            if not isinstance(content, list):
                continue
            for block in content:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "text":
                    text = block.get("text")
                    if isinstance(text, str):
                        parts.append(text)
                else:
                    first = _refusal_line(block)
                    if first:
                        refused.append(first)
    digest = "\n".join(parts)
    if len(digest) > cap:
        digest = digest[-cap:]
    if refused:
        digest += "\n\n## Refused acts\n" + "\n".join(refused[-REFUSED_MAX_LINES:]) + "\n"
    return digest


def _repo_top_level(cwd):
    """The repo top level. The hook input's own `cwd` already is that top level in
    normal use (the session's project directory); record it as given, so the path
    this hook writes is the same string the rest of the session already uses."""
    return cwd


# The ids a rewritten handoff must keep (reread_check judges the rewrite against this set): a PR number `#N`, a
# feedback id `fb-HHMM-N`, and a step, lane or plan id `step:<slug>`, `lane:<slug>` or `plan:<slug>`. A job id is not
# stored: a job counts only while it still runs at the check. A slug ends at the first character that is no word character
# or hyphen.
_KEPT_PR = re.compile(r"(?<![\w&#])#\d{1,6}\b")
_KEPT_FB = re.compile(r"\bfb-\d+(?:-\d+)+\b")
_KEPT_ITEM = re.compile(r"(?<![\w/-])(?:step|lane|plan):[\w-]+")
# A line that names another repository by an owner/repo pair, a URL or a github.com name (names_other_repo). A bare repo
# name is told apart at the write, from the owner's repo list (reread_check.gather_proofs).
_REPO_PAIR = re.compile(r"(?<![\w./-])[A-Za-z0-9_-]+/[A-Za-z0-9_-]+(?![\w/-]|\.\w)")
WORDS_KEPT = 300   # most distinct words stored for one `#N`; a `#N` with more is UNKNOWN at the write, and kept
IDS_KEPT = 200   # most `#N` ids stored; an id past it is UNKNOWN at the write, and kept


def kept_tokens(text):
    """The `#N`, `fb-`, `step:`, `lane:` and `plan:` tokens `text` holds, each once, in order of first sight."""
    found = [(m.start(), m.group(0)) for rx in (_KEPT_PR, _KEPT_FB, _KEPT_ITEM) for m in rx.finditer(text)]
    return list(dict.fromkeys(tok for _, tok in sorted(found)))


# A whole `github.com` host. A hit only marks the line's `#N` ids foreign, which keeps them, so a miss is the unsafe side.
_GITHUB_HOST = re.compile(r"(?<![\w-])github\.com(?![\w-])", re.I)


def names_other_repo(line, own=None):
    """True when `line` names a repository other than `own`, a (owner, repo) pair or None: an owner/repo pair, a URL, or
    a github.com name. This repo's own pair, and a github.com URL of it, are not another repo. A bare name is not told here."""
    if own:
        line = re.sub(r"(?:https?://)?github\.com[/:]%s/%s(?![\w.-])\S*" % tuple(re.escape(p) for p in own), " ", line, flags=re.I)
    return (any(not own or m.group(0).lower() != "%s/%s" % (own[0].lower(), own[1].lower())
                for m in _REPO_PAIR.finditer(line)) or "://" in line or _GITHUB_HOST.search(line) is not None)


def line_words(line):
    """The distinct lowercase words of `line`: the unit the write compares with the owner's repo names (reread_check.
    names_a_repo). One home, so the words PreCompact stores and the words the write reads are cut the same way."""
    return {w.rstrip(".-") for w in re.findall(r"[a-z0-9_][\w.-]*", line.lower())}


def pr_words(text, own=None):
    """(foreign, words) for the `#N` ids of `text`. `foreign` is each id with an occurrence on a line that names another
    repository (names_other_repo): never proved done from this repo. `words` is {id: sorted words} for the other ids: every
    distinct word of every line that holds the id, in full (line_words), so the write judges the whole line. An id whose
    words pass WORDS_KEPT, or that comes after IDS_KEPT ids, has no entry: it is UNKNOWN at the write, and kept."""
    foreign, words, over = [], {}, set()
    for line in text.splitlines():
        ids = [m.group(0) for m in _KEPT_PR.finditer(line)]
        if not ids:
            continue
        if names_other_repo(line, own):
            foreign += ids
            continue
        found = line_words(line)
        for each in ids:
            if each in over:
                continue
            if each not in words and len(words) >= IDS_KEPT:
                over.add(each)
                continue
            words.setdefault(each, set()).update(found)
            if len(words[each]) > WORDS_KEPT:
                over.add(each)
                del words[each]
    foreign = list(dict.fromkeys(foreign))
    return foreign, {k: sorted(v) for k, v in words.items() if k not in foreign}


def own_repo(cwd):
    """This repo's (owner, repo): the GH_REPO variable gh itself reads ([HOST/]OWNER/REPO) when it is set, else the origin
    url (mail.repo_parts, read by name: a hook never dies for it). None when neither names it."""
    try:
        env = [p for p in os.environ.get("GH_REPO", "").split("/") if p]
        if len(env) >= 2:
            return env[-2], env[-1]
        import importlib
        return importlib.import_module("mail").repo_parts(cwd)
    except Exception:
        return None


def _handoff_text(session_id):
    """The handoff as it stands now: "" when it does not exist, None when it cannot be read."""
    try:
        with open(handoff_path(session_id), "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except FileNotFoundError:
        return ""
    except Exception:
        return None


def _baseline_tokens(text, cwd=None):
    """(kept tokens, foreign `#N` tokens, {`#N`: words}) of the handoff text, or None when there is no text to judge."""
    if text is None:
        return None
    try:
        return (kept_tokens(text),) + pr_words(text, own_repo(cwd) if cwd else None)
    except Exception:
        return None


_HEADING_LINE = re.compile(r"^#{1,6}[ \t]+(.*)")


def _tagged_lines(text):
    """[(line number, section heading, line)] of `text`, spacing folded, blank lines and headings left out. A premise's
    `Checked` stamp is cut first: a rewrite restamps premises, and a restamp drops nothing."""
    section, found = "", []
    for number, raw in enumerate(strip_premise_checks(text).splitlines(), 1):
        head = _HEADING_LINE.match(raw)
        if head:
            section = " ".join(head.group(1).split())
            continue
        line = " ".join(raw.split())
        if line:
            found.append((number, section, line))
    return found


def removed_numbered(before, after):
    """[(line number in `before`, section, line)] of each line of `before` that `after` lacks. A line moved to another
    section is kept."""
    kept = {line for _, _, line in _tagged_lines(after)}
    return [row for row in _tagged_lines(before) if row[2] not in kept]


def removed_lines(before, after):
    """removed_numbered, as [(section, line)]."""
    return [(section, line) for _, section, line in removed_numbered(before, after)]


def dropped_lines(before, after):
    """removed_lines, each once, as "<section>: <line>"."""
    return list(dict.fromkeys("%s: %s" % pair for pair in removed_lines(before, after)))


def cuts_path(stem):
    """The lines that handoff writes removed from <stem>.md since its last compaction, one JSON value per line:
    `[section, line]` (in a copy, `[section, line, old session id]`), or `{"more": N}` for N lines an older version left
    out. Keyed by the handoff file's name, never a payload's session id: an agent's payload carries its parent's.
    PreCompact removes it once the state holds its lines; SessionEnd and sweep leave it."""
    return os.path.join(config_dir(), "state", "handoff", "%s.cuts" % stem)


def append_cuts(stem, rows, more=0):
    """Append every one of `rows` to the cut file of `stem`, then one line for `more` rows already left out. The audit
    reads the file, so no size cap cuts it. Nothing to add writes no file."""
    if not rows and not more:
        return
    out = [json.dumps(row) + "\n" for row in rows]
    if more:
        out.append(json.dumps({"more": more}) + "\n")
    path = cuts_path(stem)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write("".join(out))


def record_cuts(path, before, after):
    """A handoff write that leaves `after` over `before` at `path`: store each line it removes. The guard calls it."""
    append_cuts(os.path.splitext(os.path.basename(path))[0], removed_lines(before, after))


def read_cuts(stem):
    """(rows, count left out) of the cut file, ([], 0) when there is none, or None when it cannot be read."""
    try:
        with open(cuts_path(stem), "r", encoding="utf-8", errors="replace") as f:
            lines = f.read().split("\n")
    except FileNotFoundError:
        return [], 0
    except OSError as e:
        sys.stderr.write("swlshiv_precompaction: could not read %s: %s\n" % (cuts_path(stem), e))
        return None
    rows, more = [], 0
    for line in lines:
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict) and isinstance(item.get("more"), int):
            more += item["more"]
        elif isinstance(item, list) and len(item) in (2, 3) and all(isinstance(part, str) for part in item):
            rows.append(item)
    return rows, more


def absent_cuts(rows, text):
    """The rows whose line `text` lacks, each once."""
    kept = {line for _, _, line in _tagged_lines(text)}
    return [list(row) for row in dict.fromkeys(tuple(row) for row in rows) if row[1] not in kept]


def _read_state(session_id):
    """The session's state file as a dict, {} when it is missing or cannot be read."""
    try:
        with open(state_path(session_id), "r", encoding="utf-8") as f:
            state = json.load(f)
        return state if isinstance(state, dict) else {}
    except Exception:
        return {}


COMPARE_KEYS = ("text", "dropped", "cut_from", "cut_left_out", "listed_bytes")
_CUT_MARK = re.compile(r" \(cut in session [^()]*\)$")


def _still_dropped(items, text):
    """The stored `dropped` items (`<section>: <line>`) whose line `text` still lacks, in any section."""
    held = {line for _, _, line in _tagged_lines(text)}
    return [item for item in items if _CUT_MARK.sub("", item).split(": ", 1)[-1] not in held]


def _audited(transcript, listed_bytes):
    """True when an audit spawned after byte `listed_bytes` of `transcript`, the transcript's size at the last
    PreCompact, has replied: it read the stored list."""
    if not isinstance(listed_bytes, int):
        return False
    try:
        from reread_check import audit_reply
        return audit_reply(transcript, listed_bytes)[1] is not None
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: could not read the audit's reply: %s\n" % e)
        return False


def _compare_fields(session_id, text, transcript):
    """(fields, spent): the COMPARE_KEYS fields this compaction stores, from the handoff `text`, the state before and the
    cut file, and True when the fields hold what the cut file held. The stored fields are carried as they are when the
    handoff cannot be read or is missing, so the next readable handoff is still compared with the last one, and when
    `text` is unchanged, so a repeated PreCompact does not empty `dropped`. A changed `text` keeps each old `dropped`
    item it still lacks, and adds the lines it lost since the last one. A cut line that `text` lacks joins `dropped`;
    a copied one names its old session, which `cut_from` lists. `cut_left_out` counts the cut lines not stored.
    Once an audit has replied after the last PreCompact (_audited), the old `dropped`, `cut_from` and `cut_left_out`
    are not carried. `listed_bytes` stores the size of `transcript` for that test."""
    old = _read_state(session_id)
    before = old.get("text")
    if _audited(transcript, old.get("listed_bytes")):
        old = {k: v for k, v in old.items() if k not in ("dropped", "cut_from", "cut_left_out")}
    try:
        listed = {"listed_bytes": os.path.getsize(transcript)}
    except (OSError, TypeError):
        listed = {}
    carried = {k: old[k] for k in COMPARE_KEYS if k in old and k != "listed_bytes"}
    carried.update(listed)
    missing = not text and not os.path.exists(handoff_path(session_id))   # an empty file that exists is a real read
    if text is None or missing:
        return carried, False
    if text == before:
        fields = carried
    else:
        fields = dict(listed, text=text)
        kept = _still_dropped(old.get("dropped", []), text)
        if kept or isinstance(before, str):
            new = dropped_lines(before, text) if isinstance(before, str) else []
            fields["dropped"] = list(dict.fromkeys(kept + new))
        origins = [sid for sid in old.get("cut_from", []) if any("(cut in session %s)" % sid in item for item in kept)]
        if origins:
            fields["cut_from"] = origins
    found = read_cuts(session_id)
    if found is None:
        return fields, False
    rows, more = found
    cut = absent_cuts(rows, text)
    if cut:
        items = ["%s: %s" % (row[0], row[1]) + (" (cut in session %s)" % row[2] if row[2:] else "") for row in cut]
        fields["dropped"] = list(dict.fromkeys(fields.get("dropped", []) + items))
        origins = sorted(set(fields.get("cut_from", [])) | {row[2] for row in cut if row[2:]})
        if origins:
            fields["cut_from"] = origins
    if more:
        fields["cut_left_out"] = fields.get("cut_left_out", 0) + more
    return fields, True


def extract_path(session_id):
    """A new path for the extract of one compaction (handoff_extract.extract_text). The state file names the newest."""
    return os.path.join(config_dir(), "state", "handoff", "%s.%d.words" % (session_id, time.time_ns()))


def facts_path(session_id):
    """The facts file of the newest audit brief (handoff_facts.write_facts)."""
    return os.path.join(config_dir(), "state", "handoff", "%s.facts" % session_id)


def window_path(session_id, n):
    """Window file `n`, from 1, of the session's readable transcript window (handoff_extract.window_pages)."""
    return os.path.join(config_dir(), "state", "handoff", "%s.%d.window" % (session_id, n))


def _window_files(session_id):
    """[(n, path)] of the window files the session has on disk, a temp file a stopped run left included."""
    rx = re.compile(r"%s\.(\d+)\.window(?:\.tmp)?" % re.escape(session_id))
    folder = os.path.dirname(window_path(session_id, 1))
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    return [(int(m.group(1)), os.path.join(folder, m.group(0))) for m in map(rx.fullmatch, names) if m]


def _write_window(session_id, transcript):
    """The paths of the window files of the transcript from the previous compaction boundary on, [] when they cannot be
    made or written: the brief then asks for the transcript itself. Each file is swapped into place, and only then does
    an older run's surplus go, so a file a brief names is never absent."""
    try:
        import file_lock  # lazy: only a write reaches here
        import handoff_extract
        marks = _boundary_lines(transcript)
        pages = handoff_extract.window_pages(transcript, marks[-2] if len(marks) > 1 else 1)
        paths = [window_path(session_id, n) for n in range(1, len(pages) + 1)]
        if paths:
            os.makedirs(os.path.dirname(paths[0]), exist_ok=True)
        for path, page in zip(paths, pages):
            tmp = path + ".tmp"
            try:
                with open(tmp, "w", encoding="utf-8", errors="replace") as f:
                    f.write(page)
                file_lock.replace_file(tmp, path)
            finally:
                if os.path.lexists(tmp):
                    _remove(tmp)
        for n, path in _window_files(session_id):
            if n > len(paths):
                _remove(path)
        return paths
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: could not write the window files of the transcript: %s\n" % e)
        return []


def _audit_inputs(session_id, transcript, text):
    """(extract path or None, [[span]] of owner quotes) for this compaction, from one read of the transcript: the extract
    file holds every owner message, and each quote is a double-quoted span of the handoff `text` in his whole words
    (handoff_extract.owner_quotes). A part that fails says so on stderr and yields none."""
    try:
        import handoff_extract
        messages = handoff_extract.owner_messages(transcript)
        path = extract_path(session_id)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", errors="replace") as f:
            f.write(handoff_extract.extract_text(session_id, transcript, messages))
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: could not write the extract of the owner's words: %s\n" % e)
        return None, []
    try:
        parents = [p for p in (find_transcript(sid) for sid in handoff_extract.inherited_ids(text or "")) if p]
        found = handoff_extract.owner_quotes(messages, text or "", parents)
        return path, [[span] for span in dict.fromkeys(span for span, _line in found)]
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: the owner's quotes could not be read, so none is stored: %s\n" % e)
        return path, []


def _write_state(session_id, digest_path_, repo_top, ok, failure, tokens=None, foreign=None, words=None, compare=None,
                 extract=None, quotes=None):
    path = state_path(session_id)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    compare = compare or {}
    # `dropped` goes first, and each item gets its own line: the audit agent reads it from the file itself.
    state = {"dropped": compare["dropped"]} if "dropped" in compare else {}
    state.update({
        "digest": digest_path_,
        "repo": repo_top,
        "ok": bool(ok),
        "time": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    })
    state.update({k: compare[k] for k in COMPARE_KEYS if k in compare and k != "dropped"})
    if failure:
        state["failure"] = failure
    if tokens is not None:
        state["tokens"] = tokens
    if foreign:
        state["foreign"] = foreign
    if words:
        state["words"] = words
    if extract:
        state["extract"] = extract
    if quotes:
        state["quotes"] = quotes
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        # Unescaped: the audit quotes a dropped line's words, and Stop matches them against the handoff.
        json.dump(state, f, indent=1, ensure_ascii=False)
    import file_lock  # lazy: only a write reaches here
    file_lock.replace_file(tmp, path)


def _from_agent(payload):
    """reread_check.from_agent, the one home of the test: `agent_id`, or an agent's transcript path. Falls back to
    `agent_id` alone when that module cannot load."""
    try:
        from reread_check import from_agent
        return from_agent(payload)
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: could not tell an agent from the main session: %s\n" % e)
        return bool(payload.get("agent_id"))


def run_precompact(payload):
    if _from_agent(payload):
        # An agent's payload carries its parent's session_id; a write here would overwrite the parent's digest.
        return 0
    session_id = payload.get("session_id", "")
    transcript_path = payload.get("transcript_path", "")
    cwd = payload.get("cwd") or os.getcwd()
    repo_top = _repo_top_level(cwd)
    ensure_handoff_dir(session_id)
    try:
        if session_id:
            drop_plan_reads(session_id)
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: could not drop the plan reads: %s\n" % e)

    ok = False
    digest_path_ = None
    failure = None
    try:
        try:
            since = os.path.getmtime(handoff_path(session_id))
        except OSError:
            since = None
        digest = build_digest(transcript_path, since=since)
        digest_path_ = digest_path(session_id)
        os.makedirs(os.path.dirname(digest_path_), exist_ok=True)
        tmp = digest_path_ + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(digest)
        import file_lock  # lazy: only a write reaches here
        file_lock.replace_file(tmp, digest_path_)
        ok = True
    except Exception as e:
        failure = "could not build the digest: %s" % e
        digest_path_ = None

    try:
        text = _handoff_text(session_id)
        base = _baseline_tokens(text, cwd)
        spent = False
        try:
            compare, spent = _compare_fields(session_id, text, transcript_path)
        except Exception as e:
            compare = {}
            sys.stderr.write("swlshiv_precompaction: could not compare the handoff with the last one: %s\n" % e)
        earlier = _read_state(session_id).get("extract")
        extract, quotes = _audit_inputs(session_id, transcript_path, text)
        _write_state(session_id, digest_path_, repo_top, ok, failure,
                     *(base if base is not None else (None, None, None)), compare=compare,
                     extract=extract, quotes=quotes)
        if isinstance(earlier, str):
            _remove(earlier)
        if spent:
            _remove(cuts_path(session_id))   # only once the state holds its lines
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: could not write state: %s\n" % e)
    if failure:
        sys.stderr.write("swlshiv_precompaction: %s\n" % failure)
    return 0


def same_dir(a, b):
    """The same folder: equal after normpath, or after realpath (a short 8.3 name and
    its long name on Windows). Also used by reread_check for the handoff file."""
    if not a or not b:
        return False
    if os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b)):
        return True
    try:
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    except (OSError, ValueError):
        return False


def pointer_dir():
    return os.path.join(config_dir(), "state", "handoff", "pointers")


def reread_flag_path(session_id):
    """The flag reread_check sets after compaction. Defined here so SessionEnd can drop it."""
    return os.path.join(config_dir(), "state", "handoff", "%s.reread" % session_id)


def audit_flag_path(session_id):
    """The flag reread_check --post-compact sets beside the reread flag: the handoff audit
    (prompt step 3) is still owed. Defined here so SessionEnd and sweep can drop it."""
    return os.path.join(config_dir(), "state", "handoff", "%s.audit" % session_id)


# The audit flag's text once the hold has paused (decision precompact-handoff, item 21). No path ends a pause, so
# SessionEnd, the sweep and PostCompact leave a flag with this text alone. reread_check owns the other texts.
AUDIT_PAUSED = "paused"


def audit_paused(session_id):
    """True when the session's audit flag reads AUDIT_PAUSED. Never raises."""
    try:
        with open(audit_flag_path(session_id), "r", encoding="utf-8") as f:
            return f.read().strip() == AUDIT_PAUSED
    except OSError:
        return False


def rewrite_flag_path(session_id):
    """The flag reread_check sets when the audit spawn passes: the rewritten handoff is still to be judged at Stop.
    Defined here so SessionEnd and sweep can drop it."""
    return os.path.join(config_dir(), "state", "handoff", "%s.rewrite" % session_id)


def gone_path(session_id):
    """The proofs the guard gathers at a rewrite write: the baseline ids that may go because REST shows the PR merged or
    closed, or the owner-feedback inbox marks the feedback id closed (a JSON list). reread_check reads it at Stop and makes
    no REST call. Defined here so SessionEnd, PostCompact and sweep can drop it."""
    return os.path.join(config_dir(), "state", "handoff", "%s.gone" % session_id)


def plans_flag_path(session_id):
    """The flag reread_check --post-compact sets: from now on a spawn that names a pointed plan needs a read of it.
    Defined here so SessionEnd and sweep can drop it."""
    return os.path.join(config_dir(), "state", "handoff", "%s.plans" % session_id)


def plan_read_path(session_id, slug):
    """What the session has read of one pointed plan since its last compaction, in the re-read flag's shape
    (reread_check.write_flag). PreCompact drops it."""
    return os.path.join(config_dir(), "state", "handoff", "%s.%s.planread" % (session_id, slug))


def drop_plan_reads(session_id):
    """Remove every plan_read_path file of the session."""
    folder = os.path.dirname(plans_flag_path(session_id))
    for name in os.listdir(folder) if os.path.isdir(folder) else []:
        if name.startswith(session_id + ".") and name.endswith(".planread"):
            _remove(os.path.join(folder, name))


# A `plan:<slug>` pointer in the handoff names plans/<slug>.md on the repo's record branch.
PLAN_ID = re.compile(r"(?<![\w/-])plan:([\w-]+)")


def plan_pointers(session_id):
    """{slug: description} for each `plan:<slug>` the session's handoff holds, in order of first sight. The description
    is the words beside the pointer on its first line. {} when the handoff cannot be read."""
    try:
        with open(handoff_path(session_id), "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return {}
    found = {}
    for line in text.splitlines():
        words = " ".join(PLAN_ID.sub(" ", _LIST_MARK.sub("", line)).replace("`", " ").split())
        for m in PLAN_ID.finditer(line):
            found.setdefault(m.group(1), words)
    return found


def record_plans(slugs, cwd):
    """(ref, {slug: bytes}): the text of each plans/<slug>.md that origin/<record branch> of the checkout at `cwd`
    holds, and that ref's short name. One `git cat-file --batch` start for all the slugs; it never fetches. A plan the
    ref does not hold is left out. A failed read gives ("", {}), so a caller can tell it from a plan that is not there.
    Never raises."""
    try:
        import _nowindow
        from guard_core import layout_module
        from local_time import repo_root
        root = repo_root(cwd or os.getcwd())
        if not root:
            return "", {}
        ref = "origin/" + layout_module().record_branch(root)
        asked = "".join("refs/remotes/%s:plans/%s.md\n" % (ref, slug) for slug in slugs)
        done = _nowindow.run(["git", "-C", root, "cat-file", "--batch"], input=asked.encode("utf-8"),
                             capture_output=True)
        if done.returncode != 0:
            return "", {}
        out, found, at = done.stdout, {}, 0
        for slug in slugs:   # per object: `<oid> <type> <size>`, the bytes and a newline, or `<asked> missing`
            end = out.find(b"\n", at)
            if end < 0:
                break
            head, at = out[at:end].split(), end + 1
            if len(head) == 3 and head[2].isdigit():
                if head[1] == b"blob":
                    found[slug] = out[at:at + int(head[2])]
                at += int(head[2]) + 1
        return ref, found
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: could not read the plans: %s\n" % e)
        return "", {}


def plan_note(session_id, cwd):
    """The reorient lines on the handoff's plan pointers: each one's description and the plan's title line, or
    `not found: <pointer>`, or `unknown: <pointer>` when the record branch could not be read. The print is no read of a
    plan: it shows a title only. "" with no pointer, and then no git starts. Never raises."""
    try:
        pointed = plan_pointers(session_id)
        if not pointed:
            return ""
        ref, texts = record_plans(list(pointed), cwd)
        lines = []
        for slug, words in pointed.items():
            if not ref:
                lines.append("unknown: plan:%s %s | the record branch could not be read" % (slug, words))
                continue
            if slug not in texts:
                lines.append("not found: plan:%s" % slug)
                continue
            body = [line for line in texts[slug].decode("utf-8", "replace").splitlines() if line.strip()]
            title = next((line for line in body if line.startswith("#")), body[0] if body else "")
            lines.append("plan:%s %s | title: %s" % (slug, words, title.lstrip("# ").strip()))
        note = "\nPlans the handoff points at:\n" + "\n".join(lines)
        encoding = sys.stdout.encoding or "utf-8"   # a console that cannot hold a character must not lose the message
        return note.encode(encoding, "replace").decode(encoding)
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: plan pointers: %s\n" % e)
        return ""


def record_dir(session_id, cwd):
    """Record the session's project dir in <sid>.dir, so the clear fallback finds a session
    that never compacted. Every handoff hook that runs for a session calls this."""
    if not session_id or not cwd:
        return
    path = os.path.join(os.path.dirname(state_path(session_id)), "%s.dir" % session_id)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(cwd)


def recorded_dir(session_id):
    """The project dir of a session: its .dir record, else the PreCompact state's repo."""
    try:
        with open(state_path(session_id)[:-len(".json")] + ".dir", "r", encoding="utf-8") as f:
            return f.read()
    except OSError:
        pass
    try:
        with open(state_path(session_id), "r", encoding="utf-8") as f:
            return json.load(f).get("repo")
    except Exception:
        return None


def run_session_end(payload):
    """SessionEnd: record the dir for any reason. Only reason `clear` leaves a pointer to
    the old session, and drops that session's re-read, audit, rewrite, gone and plan flags."""
    session_id = payload.get("session_id", "")
    if not session_id:
        return 0
    cwd = payload.get("cwd") or os.getcwd()
    record_dir(session_id, cwd)
    if payload.get("reason") != "clear":
        return 0
    paused = audit_paused(session_id)
    for flag in (reread_flag_path(session_id), audit_flag_path(session_id), rewrite_flag_path(session_id),
                 gone_path(session_id), plans_flag_path(session_id)):
        if paused and flag == audit_flag_path(session_id):
            continue   # no path ends a pause
        try:
            os.remove(flag)
        except OSError:
            pass
    extract = _read_state(session_id).get("extract")
    if isinstance(extract, str):
        _remove(extract)
    for _n, window in _window_files(session_id):
        _remove(window)
    if os.path.lexists(facts_path(session_id)):
        _remove(facts_path(session_id))
    drop_plan_reads(session_id)
    os.makedirs(pointer_dir(), exist_ok=True)
    path = os.path.join(pointer_dir(), "%s.json" % session_id)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"session_id": session_id, "cwd": cwd}, f)
    import file_lock  # lazy: only a write reaches here
    import git_reads  # the one home of the read cap
    # The app cuts this event before replace_file's own window ends, so the write takes the total-time cap of a SessionEnd read.
    if hasattr(git_reads, "READ_TOTAL_SECONDS"):
        file_lock.replace_file(tmp, path, give_up_at=time.monotonic() + git_reads.READ_TOTAL_SECONDS)
    else:  # an older git_reads.py beside this file: replace_file's own window, so the pointer is still written
        file_lock.replace_file(tmp, path)
    return 0


def _record_age(path):
    """Sort key of one transcript copy: it opens, its last record's `timestamp`, its file time. Cost: read from the end
    only as far as the first record that has a `timestamp`."""
    mtime = os.path.getmtime(path)
    try:
        times = (r.get("timestamp") for r in _lint_transcript().tail_records(path, None))
        return True, next((t for t in times if isinstance(t, str)), ""), mtime
    except OSError:
        return False, "", mtime


def find_transcript(session_id):
    """The <config dir>/projects/<project>/<session_id>.jsonl with the latest record, or "" when none exists. The file
    written last can be a stale copy: Claude Code appends records with no `timestamp` to an old one."""
    root = os.path.join(config_dir(), "projects")
    try:
        found = [os.path.join(root, d, "%s.jsonl" % session_id) for d in os.listdir(root)]
        found = [p for p in found if os.path.isfile(p)]
        if len(found) > 1:
            return max(found, key=_record_age)
        return found[0] if found else ""
    except OSError:
        return ""


def _boundary_lines(transcript):
    """The 1-based line numbers of the transcript's `compact_boundary` records, [] when it cannot be read."""
    lines = []
    try:
        with open(transcript, "rb") as f:
            for n, line in enumerate(f, 1):
                if b"compact_boundary" in line:
                    try:
                        rec = json.loads(line)
                    except ValueError:
                        continue
                    if rec.get("type") == "system" and rec.get("subtype") == "compact_boundary":
                        lines.append(n)
    except OSError:
        return []
    return lines


def _write_facts(session_id, transcript, cwd):
    """The facts file's path, or None when none was written: an older one then goes, so no brief names stale facts.
    A session with no handoff has no line to check, and gets none."""
    path = facts_path(session_id)
    try:
        import importlib
        # By name, not an import statement: only --audit-brief reads the live state, so the guard never runs handoff_facts.
        handoff_facts = importlib.import_module("handoff_facts")
        text = _handoff_text(session_id)
        numbers = [int(t[1:]) for t in kept_tokens(text or "") if t.startswith("#")]
        own = own_repo(cwd)
        foreign = {int(t[1:]) for t in pr_words(handoff_facts.without_branches(text or ""), own)[0]}
        if text and handoff_facts.write_facts(path, text, numbers, foreign, transcript, own, cwd):
            return path
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: could not write the facts file: %s\n" % e)
    if os.path.lexists(path):
        _remove(path)
    return None


def audit_brief(session_id, transcript, pages=(), facts=None):
    """The audit agent's brief (prompt step 3), with the transcript path, the compaction boundaries, the handoff path,
    the extract of the owner's words and the feedback log filled in, the window files of the transcript when `pages`
    names them (_write_window), and the facts file when `facts` is its path (_write_facts). Its first line carries the audit marker, and the transcript path is on a line of its own:
    reread_check.audit_spawn lets a spawn clear the audit only when its brief names the session's transcript path,
    and reread_check's Stop judgment reads the MISSING, STALE and DONE lists this brief asks for."""
    marks = _boundary_lines(transcript) if transcript else []
    where = ("`compact_boundary` records at transcript lines %s: start at the second to last of them (the "
             "previous compaction), or at line 1 when there are fewer than two" % ", ".join(map(str, marks))) if marks else (
             "no `compact_boundary` record found: start at line 1")
    # The brief names the file and never pastes the lines: handoff text in a spawn prompt can trip the brief checks.
    state = state_path(session_id)
    stored = _read_state(session_id)
    dropped = ("the `dropped` list at the top of %s holds the handoff lines dropped at the handoff's last change "
               "between compactions, and the lines that a handoff write removed; read it. A line leaves that list once an "
               "audit has replied after it was listed, so no later audit repeats your check. Skip a dropped line when the handoff still says the same thing, or "
               "when the window shows it landed, was answered or was withdrawn. Also skip it when an earlier "
               "audit reply in the window listed it DONE or STALE, or when `gh pr view N --json state` shows its "
               "PR merged or closed, but only when no other open work remains on that line. List every other "
               "dropped line under MISSING, with one backticked token: a verbatim run of the lost words that names that "
               "part alone, never an id the handoff still holds."
               % state) if stored.get("dropped") else (
               "no dropped lines are stored in %s." % state)
    for old in stored.get("cut_from", []):
        dropped += " A line marked `(cut in session %s)` was removed in that session, whose transcript is %s ." % (
            old, find_transcript(old) or "<config dir>/projects/<project>/%s.jsonl" % old)
    if stored.get("cut_left_out"):
        dropped += " %d more cut lines were not stored; read the handoff writes in the window." % stored["cut_left_out"]
    extract = stored.get("extract")
    import local_time
    inbox = local_time.inbox_paths(session_id)
    named = ["Window files: %s" % " to ".join([pages[0], pages[-1]] if len(pages) > 1 else pages)] if pages else []
    rest = ("The window files hold the transcript from the Boundary on, one entry a line, `L<transcript line>` first; a "
            "shortened entry and a left-out result say so; in the first turn, read the Handoff, the Feedback log and "
            "every window file whole, with parallel Read calls and `allow_large: true`, and the Extract, in pieces when it is "
            "long; write no script to read the transcript; open an entry that is shortened or left out with "
            "`sed -n '<line>p'` on the Transcript whenever it may matter."
            ) if pages else "Read the transcript from the Boundary on for what else happened."
    return "\n".join([
        "Audit: compare this session's handoff with its transcript and the owner's messages, and list what the handoff "
        "lacks. Read only.",
        "",
        "Transcript: %s" % (transcript or "<config dir>/projects/<project>/%s.jsonl" % session_id),
        "Handoff: %s" % handoff_path(session_id),
        "Extract: %s" % (extract if isinstance(extract, str) and os.path.isfile(extract) else
                         "none was written, so read every message the owner typed from the transcript itself"),
        "Feedback log: %s" % (inbox[0] if inbox else "none"),
        "Facts: %s" % (facts or "none was written"),
        *named,
        "Boundary: %s. A boundary is a `compact_boundary` system record and the summary that follows it; "
        "a line that only quotes the text is no boundary." % where,
        "Dropped lines: %s" % dropped,
        "",
        "The Extract file holds every message the owner typed in this session, from its start, each with its "
        "transcript line and Central time. Read all of it, in pieces when it is long. Read the Feedback log too, when "
        "it exists. " + rest,
        "",
        "The Facts file says what was true when this brief was printed, for the PRs, cards, jobs and branches the "
        "handoff names; it lists every running job unless it says jobs: UNKNOWN. Read it whole. It outranks the handoff "
        "and the compaction summary. List each handoff line that it contradicts under STALE, with the true value after "
        "the token. The token of such a line is a run of its wrong words, never a bare id, so the id stays in the "
        "handoff. An UNKNOWN line proves nothing. For a changeable claim the file lacks, such as a CI run or a lease, "
        "read it now or say UNKNOWN.",
        "",
        "Reply as three lists, each under its own heading line `MISSING`, `STALE` or `DONE`. "
        "One item per line, each with exactly one backticked token that names it: a PR as `#N`, a feedback id "
        "as `fb-HHMM-N`, a step as `step:<slug>`, a lane as `lane:<slug>`, a plan as `plan:<slug>`, a background job or "
        "agent by its id, a decision, rule or file by its name. List every item. No line limit.",
        "- MISSING: rulings, open PRs, running jobs and agents, questions owed, and work in the transcript that the "
        "handoff lacks. Also each ask or ruling of the owner, from any time in the session, that is not done, not "
        "answered and not withdrawn and that the handoff does not state.",
        "  For an ask of the owner, the token is a verbatim run of his words, more than one word, that names that ask alone and that the "
        "handoff does not already hold. After it, on the same line, give his words in full, the Central time and "
        "`L<transcript line>`.",
        "  An id alone, such as a PR, lane or step name, does not hold an ask: the handoff must say what he asked.",
        "  A handoff line that says done when only part is done: list the open part under MISSING.",
        "- STALE: handoff lines the transcript replaced.",
        "- DONE: handoff lines whose work landed on main, or whose question or feedback id is answered, closed or "
        "withdrawn. A step or lane whose work is finished is DONE too.",
        "Each DONE line says in words how its work landed: `merged`, `landed`, `closed`, `answered` or `withdrawn`, "
        "such as `merged`. A PR number alone says no landing. A STALE line frees no quote of the owner. A quote is "
        "freed only by a DONE list item (`- `) that names no PR but the one its token names.",
        "",
    ])


def run_audit_brief(payload, argv):
    """--audit-brief: print the audit brief. The session comes from the payload on stdin, else from the handoff path
    after --handoff (its file name is <session_id>.md); the transcript path from the payload, else find_transcript's
    pick for that session."""
    session_id = payload.get("session_id") if isinstance(payload.get("session_id"), str) else ""
    if not session_id and "--handoff" in argv[:-1]:
        session_id = os.path.splitext(os.path.basename(argv[argv.index("--handoff") + 1]))[0]
    if not session_id:
        sys.stderr.write("swlshiv_precompaction: --audit-brief needs a session: stdin JSON with session_id, "
                         "or --handoff <path>\n")
        return 0
    transcript = payload.get("transcript_path")
    transcript = transcript if isinstance(transcript, str) and transcript else find_transcript(session_id)
    cwd = payload.get("cwd") or recorded_dir(session_id) or os.getcwd()
    pages = _write_window(session_id, transcript)
    sys.stdout.write(audit_brief(session_id, transcript, pages, _write_facts(session_id, transcript, cwd)))
    return 0


def _newest(paths):
    return max(paths, key=os.path.getmtime) if paths else None


def _remove(path):
    """Delete one file. A failure is logged, naming the file: a silent failure hides it."""
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    except OSError as e:
        sys.stderr.write("swlshiv_precompaction: could not remove %s: %s\n" % (path, e))


def pointers():
    """{pointer file: (old session id, project dir)}; (None, None) for a malformed one."""
    found = {}
    pdir = pointer_dir()
    for name in os.listdir(pdir) if os.path.isdir(pdir) else []:
        if not name.endswith(".json"):
            continue
        path = os.path.join(pdir, name)
        try:
            with open(path, "r", encoding="utf-8") as f:
                ptr = json.load(f)
            sid, pcwd = ptr["session_id"], ptr["cwd"]
            if not (isinstance(sid, str) and sid and isinstance(pcwd, str)):
                raise ValueError
        except OSError:
            continue   # unreadable now, maybe in use: leave it
        except Exception:
            sid = pcwd = None
        found[path] = (sid, pcwd)
    return found


def sweep(cwd):
    """Drop records no session can use: a malformed pointer, a pointer for this dir whose
    session has no handoff, and a .dir, .reread, .audit, .rewrite, .gone, .checkpoint, .plans, .planread, .words, .window or .facts
    record or a .window.tmp or .facts.tmp file older than STALE_AGE (a paused .audit excepted). Another dir's pointer stays: that dir can be mid-/clear. Each failed delete is logged."""
    for path, (sid, pcwd) in pointers().items():
        if sid is None or (same_dir(pcwd, cwd) and not os.path.isfile(handoff_path(sid))):
            _remove(path)
    sdir = os.path.dirname(state_path("x"))
    now = time.time()
    for name in os.listdir(sdir) if os.path.isdir(sdir) else []:
        base, ext = os.path.splitext(name)
        path = os.path.join(sdir, name)
        flat = ext in (".dir", ".reread", ".audit", ".rewrite", ".gone", ".checkpoint", ".plans") and "." not in base
        if (flat or ext in (".planread", ".words", ".window", ".facts") or name.endswith((".window.tmp", ".facts.tmp"))) and os.path.isfile(path):
            try:
                old = now - os.path.getmtime(path) > STALE_AGE
            except OSError:
                continue
            if old and not (ext == ".audit" and audit_paused(base)):   # no path ends a pause
                _remove(path)


def find_newest_handoff(cwd, usable):
    """The newest handoff file of a session recorded in this dir, or None."""
    sdir = os.path.dirname(state_path("x"))
    sids = set()
    for name in os.listdir(sdir) if os.path.isdir(sdir) else []:
        base, ext = os.path.splitext(name)
        if ext in (".dir", ".json") and "." not in base:
            sids.add(base)  # skips <sid>.nudge.json and <sid>.digest.md
    return _newest([handoff_path(s) for s in sids
                    if usable(s) and same_dir(recorded_dir(s), cwd)])


_PARENT_FLAG_RX = re.compile(r"(?:^|\s)(--resume|-r|--session-id)[ =]([A-Za-z0-9_-]+)(?=\s|$)")


def _ps(column, pid):
    """One `ps` column of one process, or "" when `ps` cannot run or has no such process."""
    try:
        import _nowindow  # the one home of a no-window child start, and of the bounded ps read
    except ImportError:  # a hook never dies for a missing helper
        return ""
    out = _nowindow.run_text(["ps", "-ww", "-o", "%s=" % column, "-p", str(pid)])
    return "" if out.startswith(_nowindow.PS_DOWN) else out.strip()


def fork_parent(session_id):
    """The session this fork came from, read from the flags of the process that started this hook:
    `--resume <parent>` (or `-r`) with `--fork-session`, and `--session-id <this session>` when the app sets one. "" when
    unknown. The payload names no parent and the fork's transcript does not exist yet at SessionStart.
    The walk up stops at the first process with the flags, or at a claude process without them, so an
    outer claude's flags are never read. The arguments are never printed (decision process-args-guard).
    No `ps` (Windows) gives "". Cost: at most 3 `ps` starts per level, 5 levels, on a fork start only."""
    pid = os.getppid()
    for _ in range(5):
        args = _ps("command", pid)
        if "--fork-session" in args.split():
            flags = dict(_PARENT_FLAG_RX.findall(args))
            if flags.get("--session-id", session_id) != session_id:
                return ""
            return flags.get("--resume") or flags.get("-r", "")
        if not args or os.path.basename(_ps("comm", pid)) == "claude":
            return ""
        up = _ps("ppid", pid)
        if not up.isdigit() or int(up) <= 1:
            return ""
        pid = int(up)
    return ""


def run_reorient_cleared(payload):
    """clear: the newest pointer for this dir, which is used up and deleted. Its session's
    handoff is named, or none when it has none: never another session's. With no pointer, the newest
    handoff for the dir. ponytail: matches by dir only, so two sessions clearing in one dir at once
    can swap pointers (docs/decisions/precompact-handoff.md, item 8). fork: no pointer and no folder
    guess, only the handoff of the parent fork_parent() reads, or none.
    With a handoff named and this session's id known, it copies that handoff to this session's path
    (inherit_handoff); a refused copy leaves the old wording, which asks for a rewrite from the old file."""
    session_id = payload.get("session_id", "")
    cwd = payload.get("cwd") or os.getcwd()
    ensure_handoff_dir(session_id)
    mine = handoff_path(session_id)

    def usable(sid):
        return bool(sid) and sid != session_id and os.path.isfile(handoff_path(sid))

    ptr = None
    forked = payload.get("source") == "fork"
    if not forked:
        found = {p: sid for p, (sid, pcwd) in pointers().items() if sid and same_dir(pcwd, cwd)}
        ptr = _newest(found)
    if ptr:
        _remove(ptr)
        old = handoff_path(found[ptr]) if usable(found[ptr]) else None
    elif forked:
        parent = fork_parent(session_id)
        old = handoff_path(parent) if usable(parent) else None
    else:
        old = find_newest_handoff(cwd, usable)
    if not old:
        if forked:
            print("This session started after a fork. There is no handoff to name: the session it "
                  "came from is unknown or has none. Your handoff is %s. Write it as you work; never "
                  "append." % mine)
            return 0
        print("This session started after /clear or a fork. There is no handoff for this "
              "project dir. Your handoff is %s. Write it as you work; never append." % mine)
        return 0
    old_id = os.path.splitext(os.path.basename(old))[0]
    if not session_id:
        # The new id is unknown, so no copy: the session runs the command, which reads its id from the env.
        print("This session started after /clear or a fork. Read %s first; it is the handoff of "
              "the session this one follows. Run `%s %s` to copy it to your own handoff, then "
              "follow %s and rewrite that copy whole; never append. Confirm checkout and branch before any "
              "git write. Then continue the last task.%s"
              % (old, os.path.join(config_dir(), "bin", "handoff-inherit"), old_id, prompt_path(),
                 premise_note(old, True)))
        return 0
    copied, why = inherit_handoff(old_id, session_id)
    if copied:
        print("This session started after /clear or a fork. Read %s first; it is your handoff, a copy of "
              "the handoff of the session this one follows (%s). Then follow %s and rewrite it whole; "
              "never append. Confirm checkout and branch before any git write. Then continue the last "
              "task.%s" % (mine, old, prompt_path(), premise_note(old, True)))
        return 0
    if why:
        sys.stderr.write("swlshiv_precompaction: no copy of %s: %s\n" % (old, why))
    print("This session started after /clear or a fork. Read %s first; it is the handoff of "
          "the session this one follows. The copy was refused; `%s %s` copies it by hand. Then follow %s and "
          "rewrite your own handoff at %s from it. Rewrite it whole; never append. Confirm checkout and "
          "branch before any git write. Then continue the last task.%s"
          % (old, os.path.join(config_dir(), "bin", "handoff-inherit"), old_id, prompt_path(), mine,
             premise_note(old, True)))
    return 0


def inbox_note(session_id):
    """The owner feedback inbox's "After compaction" line (decision owner-feedback-inbox): the open
    item ids (ruling, task, standing) from <session_id>.inbox.md. "" when there is nothing to say.
    Never raises: the reorient message must still print."""
    try:
        import feedback_guard
        import local_time
        paths = local_time.inbox_paths(session_id)
        if paths is None or not os.path.exists(paths[0]):
            return ""
        with open(paths[0], encoding="utf-8") as f:
            ids = feedback_guard.open_ids(feedback_guard.parse(f.read()))
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: inbox note failed: %s\n" % e)
        return ""
    if not ids:
        return ""
    return (" Open feedback items: %s. Keep each standing item in the handoff, and give"
            " each ruling and task its tracked home: a decision record or rule, or the"
            " repo's todo or debt store." % ", ".join(ids))


def _premise_lines(text, name=None):
    """[(id, kind, line)] of the premise lines in the premises section of `text`, in order, one entry per id (the
    first wins). `line` is the whole line. [] when the section is missing or holds no line. `name` is the
    marker's premises name, when the caller has it; else the prompt is read for it."""
    head = _premises_head(name).search(text)
    if not head:
        return []
    body = text[head.end():]
    end = re.search(r"^#{1,2}[ \t]", body, re.M)
    if end:
        body = body[:end.start()]
    found = {}
    for m in _PREMISE_LINE.finditer(body):
        stop = body.find("\n", m.end())
        found.setdefault(m.group(1), ((m.group(2) or "").strip().lower(), body[m.start():stop if stop >= 0 else len(body)]))
    return [(pid, kind, line) for pid, (kind, line) in found.items()]


def handoff_premises(path):
    """[(id, kind)] of the premise lines in the handoff's premises section, in order,
    one entry per id. [] when the file is unreadable or the section is missing or has no line.
    Reads text only. A kind outside PREMISE_KINDS is kept as written, so the caller lists it."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
    except (OSError, ValueError):  # ValueError: a byte that is not UTF-8
        return []
    return [(pid, kind) for pid, kind, _line in _premise_lines(text)]


# The parts of a premise line that the checked-stamp rule reads (decision precompact-handoff, item 15). The stamp is
# the line's text from its last `Checked` (or `Re-checked`) word to its end, so a spelling such as `Checked: x` counts.
_CHECKED_WORD = re.compile(r"\b(?:Re-?c|C)hecked\b")
_STAMP_LEAD = re.compile(r"^(?:re-?)?checked\b[ \t:]*")
_LINE_SOURCE = re.compile(r"\bSource:[ \t]*(.*)")
# A Source token: a URL, a path (with a slash, or a file name with an extension), a 7+ hex hash with a digit, a
# backticked command, or the slug or number after a record word (a run or job id has six digits or more). Text
# outside these is no token.
_TOKEN_PATH = re.compile(r"https?://[^\s)`\]>]+|(?<![\w./~-])((?:[\w.~-]+(?:/[\w.~-]+)+)|(?:[\w-]+(?:\.[\w-]+)*\.[A-Za-z][A-Za-z0-9]{1,4}))(?::\d+(?:-\d+)?)?(?![\w/])")
_TOKEN_HASH = re.compile(r"(?<![\w./-])[0-9a-f]{7,40}(?![\w-])")
_TOKEN_TICKS = re.compile(r"`([^`\n]+)`")
_TOKEN_RECORD = re.compile(r"\b(?:decision|debt|record|step|rule|lane|roadmap step|item)[ \t]+`?([a-z][a-z0-9]*(?:-[a-z0-9]+)+)\b"
                           r"|\b(?:PR|pull request|issue)[ \t]+#?(\d+)\b"
                           r"|\b(?:run|job)[ \t]+#?(\d{6,})\b", re.I)
# A shell call that reads backs a premise; one that writes does not.
READ_TOOLS = ("Read", "Grep", "Glob", "WebFetch", "WebSearch") + SHELL_TOOLS
READ_MCP_WORDS = ("get", "list", "read", "query", "search", "view")
# A whole name segment that makes an MCP tool a writer or a sender, whatever else its name says.
WRITE_MCP_WORDS = ("write", "create", "update", "delete", "send", "set", "post", "add", "remove", "merge", "push",
                   "resolve", "submit", "edit", "put", "patch", "run", "trigger", "reply", "comment", "fork")
SHELL_WRITES = ("rm", "mv", "cp", "touch", "mkdir", "tee", "chmod", "ln", "install", "truncate", "dd")
# A PATH probe: the shell asks whether a tool is on PATH. A probe that finds nothing exits non-zero, and that failure is
# the proof of an absence claim. `X --version` counts only as the whole command's first word: after `python -m`, `npx` or
# `uvx` it asks a wrapper, not PATH.
PATH_PROBE = re.compile(r"\bcommand\s+-v\b|\bwhere(?:\.exe)?\s+\S|\bwhich\s+\S|\bGet-Command\b|\A\s*\S+\s+--version\b", re.I)


def source_tokens(source):
    """The tokens of a premise's Source text, in order, each once. [] when it holds none: then any one read backs it."""
    found = [m.group(1).strip() for m in _TOKEN_TICKS.finditer(source)]
    for m in _TOKEN_PATH.finditer(source):
        token = (m.group(1) or m.group(0)).rstrip(".,;")
        for lead in ("./", "~/"):
            token = token[len(lead):] if token.startswith(lead) else token
        found.append(token)
    found += [m.group(0) for m in _TOKEN_HASH.finditer(source) if any(c.isdigit() for c in m.group(0))]
    found += [m.group(1) or m.group(2) or m.group(3) for m in _TOKEN_RECORD.finditer(source)]
    return [t for t in dict.fromkeys(found) if t]


def premise_stamps(text, name=None):
    """{id: (kind, source, stamp)} of the premise lines in `text`. `stamp` is the line's text from its last `Checked`
    or `Re-checked` word to its end, lowercased, spaces folded, a closing period dropped, or None when the line has
    none. `source` is the text after `Source:` up to the stamp, minus a closing period, or "" when the line has none.
    `name` as in _premise_lines."""
    stamps = {}
    for pid, kind, line in _premise_lines(text if isinstance(text, str) else "", name):
        words = list(_CHECKED_WORD.finditer(line))
        at = words[-1].start() if words else len(line)
        stamp = " ".join(line[at:].lower().split()).rstrip(" .") if words else None
        source = _LINE_SOURCE.search(line[:at])
        stamps[pid] = (kind, source.group(1).strip().rstrip(".").strip() if source else "", stamp)
    return stamps


def _stamp_value(stamp):
    """What a stamp says after its `Checked` word, or "" when it says nothing (or `stamp` is None)."""
    return _STAMP_LEAD.sub("", stamp, count=1) if stamp else ""


def stamp_changes(before, after, name=None):
    """[(id, tokens)] of the premises of `after` whose stamp, spelling included, is new or differs from `before`'s, and
    that need evidence. A stamp with no value counts as absent. A stamp present before and absent after is a change.
    A premise whose kind in `before` is a `ruling` needs none, whatever the write relabels it to; a line new in `after`
    is judged by its own kind. `Checked never` needs none. `name` is the marker's premises name, when the caller has it."""
    old = premise_stamps(before, name)
    need = []
    for pid, (kind, source, stamp) in premise_stamps(after, name).items():
        was = old[pid][2] if pid in old else None
        if not _stamp_value(stamp):
            stamp = None
        if not _stamp_value(was):
            was = None
        if (old[pid][0] if pid in old else kind) == PREMISE_KINDS[0] or stamp == was or _stamp_value(stamp) == "never":
            continue
        need.append((pid, source_tokens(source)))
    return need


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, int) and not isinstance(value, bool):  # an MCP read's number field backs a PR or issue number
        yield str(value)
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _is_read(name):
    """True for a tool that reads: a read tool, a shell, or an MCP tool with a whole name segment of get, list, read,
    query, search or view and none of a write or send (`pull_request_review_write`, `send_message`, `resolve_review_thread`)."""
    if not isinstance(name, str):
        return False
    if not name.startswith("mcp__"):
        return name in READ_TOOLS
    parts = set(re.split(r"[^a-z0-9]+", name.rsplit("__", 1)[-1].lower()))
    return bool(parts & set(READ_MCP_WORDS)) and not parts & set(WRITE_MCP_WORDS)


def _shell_reads(command):
    """False when a shell command line changes something: a git call that writes, a write command, `sed -i`, or a
    redirect onto a file. A bandaid, not a parser: it reads segments and tokens with guard_core's splitters, and an
    unparsable segment counts as a read, the same stance as that module."""
    import guard_core
    if not isinstance(command, str):
        return True
    for segment in guard_core.split_segments(command):
        if any(sub in guard_core.GIT_WRITES for sub, _rest in guard_core.git_calls(segment)):
            return False
        tokens = guard_core.segment_tokens(segment) or []
        at = guard_core.resolve_command(tokens) if tokens else None
        if at is not None:
            word = guard_core.basename(tokens[at])
            if word in SHELL_WRITES or (word == "sed" and any(re.match(r"-[a-z]*i\b|--in-place", t) for t in tokens[at + 1:])):
                return False
        for i, token in enumerate(tokens):
            m = re.match(r"^\d?>>?(.*)$", token)
            target = (m.group(1) or (tokens[i + 1] if i + 1 < len(tokens) else "")) if m else "&"
            if m and not target.startswith("&") and target != "/dev/null":
                return False
    return True


def _same_path(a, b):
    norm = lambda p: os.path.normcase(os.path.normpath(os.path.expanduser(p)))
    return norm(a) == norm(b)


def _lint_transcript():
    """The lint/_transcript module, the one reader of a transcript's records."""
    lint = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "lint")
    if lint not in sys.path:
        sys.path.insert(0, lint)
    import _transcript
    return _transcript


def read_call_texts(records, skip=None, agents=False, failed_probes=False):
    """The text of each evidence call in `records` (a transcript's records), in order: a read-type tool_use
    (`_is_read`; a shell call must not write) of the main session after the newest `compact_boundary` record (none: the
    whole transcript). The text of a call is the strings of its input, one per line. The one reader of what this
    session read: `backed_premises` (a handoff's Checked stamp) and lint/report_guard.py (a question's Based on line)
    both call it. Not evidence: a record of an agent (isSidechain, or an agent_id), a Write or Edit, a send
    (`_transcript.SEND_TOOLS`), a Read of the path `skip`, and a call whose result failed
    (`_transcript.failed_tool_use_ids`, over all of `records`). `agents` True counts the reads of an agent's records
    too (the reply judge: a reply may relay what an agent read); the default keeps them out, as the handoff stamp and
    the question's Based on line need. `failed_probes` True keeps a failed shell call whose command is a PATH probe
    (`PATH_PROBE`): a probe that finds nothing exits non-zero, and that is the proof of an absence claim (the reply
    judge's absence check). Every other failed call stays out. Reads no file."""
    _transcript = _lint_transcript()
    failed = _transcript.failed_tool_use_ids(records)
    texts = []
    for rec in records:
        if not agents and (rec.get("isSidechain") or rec.get("agent_id")):
            continue
        if rec.get("type") == "system" and rec.get("subtype") == "compact_boundary":
            texts.clear()
            continue
        for use in _transcript.tool_uses(rec):
            name, given = use.get("name"), use.get("input")
            if not isinstance(given, dict) or name in _transcript.SEND_TOOLS or not _is_read(name):
                continue
            if use.get("id") in failed and not (
                    failed_probes and name in SHELL_TOOLS and isinstance(given.get("command"), str)
                    and PATH_PROBE.search(given["command"])):
                continue
            if name in SHELL_TOOLS and not _shell_reads(given.get("command")):
                continue
            if name == "Read" and skip and isinstance(given.get("file_path"), str) \
                    and _same_path(given["file_path"], skip):
                continue
            texts.append("\n".join(_strings(given)))
    return texts


def backed_premises(transcript, need, handoff):
    """The ids of `need` ([(id, tokens)] from stamp_changes) that the session's own transcript backs, or None when the
    transcript cannot be read or `need` is not a list of (id, tokens) pairs (the caller fails open). Evidence is a
    read-type tool_use (`_is_read`; a shell call must not write) of the main session after the newest `compact_boundary` record (none: the whole transcript) whose input
    holds a token of the premise's Source; a premise with no token is backed by any one such call. Not evidence: a
    record of an agent (isSidechain, or an agent_id), a Write or Edit, a send (`_transcript.SEND_TOOLS`), a Read of
    `handoff` itself, and a call whose result failed (`_transcript.failed_tool_use_ids`, over the whole transcript).
    One open of the transcript."""
    if not isinstance(need, (list, tuple)) or not all(
            isinstance(pair, (list, tuple)) and len(pair) == 2 and isinstance(pair[0], str)
            and isinstance(pair[1], (list, tuple)) for pair in need):
        return None
    try:
        records = _lint_transcript().read_transcript(transcript)
    except (OSError, ValueError):
        return None
    texts = read_call_texts(records, handoff)
    return {pid for pid, tokens in need
            if any(not tokens or any(t in text for t in tokens) for text in texts)}


def premise_note(path, everyone):
    """The reorient text on premises; "" when the handoff file does not exist. everyone: list
    every premise, since the handoff came from another session. Else list all but the strongest
    kind, PREMISE_KINDS[0].
    A kind outside PREMISE_KINDS is not a ruling, so it is listed."""
    if not os.path.isfile(path):
        return ""
    prem = handoff_premises(path)
    if not prem:
        note = " The handoff has no %s section. Add it per step 4." % (premises_section() or "premises")
    else:
        weak = ["%s (%s)" % (i, k or "no kind") for i, k in prem if everyone or k != PREMISE_KINDS[0]]
        note = (" Premises are statements. Check each before you act on it, then rewrite its "
                "line: %s." % ", ".join(weak)) if weak else ""
    if not everyone:
        note += " Facts in the compaction summary are notes until checked."
    return note


def size_note():
    """The reorient sentence on the handoff's size limit, "" when the limit cannot be read. The limit's one home is
    reread_check.HANDOFF_MAX_TOKENS, which imports this module, so the import waits until a call."""
    try:
        from reread_check import HANDOFF_MAX_TOKENS
        return (" The handoff holds at most %d estimated tokens; step 4 of that prompt says what to cut first."
                % HANDOFF_MAX_TOKENS)
    except Exception:
        return ""


def run_reorient(payload):
    if _from_agent(payload):   # an agent shares its parent's session_id: the handoff and its orders are the parent's
        return 0
    try:
        code = _run_reorient(payload)
        if payload.get("source") == "compact":  # a resume's line is session_start.sh's; clear and fork change the session id
            try:
                import own_session
                sys.stdout.flush()   # the read below waits on origin: the lines above must be out first
                for line in own_session.held_hat_lines(payload.get("cwd") or os.getcwd(), payload.get("session_id", ""), ask=True):
                    print(line)
            except Exception as e:
                sys.stderr.write("swlshiv_precompaction: held hat error: %s\n" % e)
        return code
    finally:
        try:
            sweep(payload.get("cwd") or os.getcwd())
        except Exception as e:
            sys.stderr.write("swlshiv_precompaction: sweep error: %s\n" % e)


def _run_reorient(payload):
    if payload.get("source") in ("clear", "fork"):
        return run_reorient_cleared(payload)
    session_id = payload.get("session_id", "")
    state = None
    try:
        path = state_path(session_id)
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                state = json.load(f)
    except Exception:
        state = None

    prompt = prompt_path()
    ensure_handoff_dir(session_id)
    handoff = handoff_path(session_id)
    plans = plan_note(session_id, payload.get("cwd") or os.getcwd())
    if not state or not state.get("ok") or not state.get("digest"):
        print("Context was compacted. Follow %s before anything else. Your handoff is "
              "%s. Rewrite it whole; never append. The digest is missing: use the "
              "compaction summary and the prior handoff instead. Confirm checkout and branch before any git write. Then "
              "continue the last task.%s%s%s%s"
              % (prompt, handoff, premise_note(handoff, False), inbox_note(session_id), size_note(), plans))
        return 0

    print("Context was compacted. Follow %s before anything else. Your handoff is %s. "
          "Rewrite it whole; never append. Use the compaction summary, the digest at %s, and the prior handoff. Confirm "
          "checkout and branch before any git write. Then continue the last task.%s%s%s%s"
          % (prompt, handoff, state.get("digest"), premise_note(handoff, False),
             inbox_note(session_id), size_note(), plans))
    return 0


def checkpoints(room):
    """Nudge message sizes for `room` tokens of messages before compaction. The top is
    room - margin, with margin = min(NUDGE_MARGIN, room // 2), so a small room keeps a
    positive top. Below the top: 200k, then +150k while below the top. A step under
    NUDGE_STEP // 2 below the top is dropped, the 200k floor included: two rewrites that
    close are one too many (room 384k: 200k, 334k; room 299k: 249k). When top <= 200k, only
    the top. For room <= 0, only room - NUDGE_MARGIN, whatever its sign."""
    margin = min(NUDGE_MARGIN, room // 2) if room > 0 else NUDGE_MARGIN
    top = room - margin
    if top <= NUDGE_FLOOR:
        return [top]
    cps = [NUDGE_FLOOR]
    while cps[-1] + NUDGE_STEP < top:
        cps.append(cps[-1] + NUDGE_STEP)
    while cps and top - cps[-1] < NUDGE_STEP // 2:
        cps.pop()
    return cps + [top]


def _model_key(name):
    """A model or modelSettings key without a trailing `[...]` tag or `-YYYYMMDD` date."""
    return re.sub(r"-\d{8}$", "", re.sub(r"\[[^\]]*\]$", "", name))


def _fraction_ok(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 1


def _flag_table_fraction(table, limit):
    """The fraction from the tengu_amber_moleskin table, or None when the table is malformed or
    has no entry for this window and entrypoint. Every entry must be a dict whose repl and sdk
    values, where present, are valid; one bad entry makes the whole table malformed."""
    if not isinstance(table, dict):
        return None
    for entry in table.values():
        if not isinstance(entry, dict):
            return None
        if any(k in entry and not _fraction_ok(entry[k]) for k in ("repl", "sdk")):
            return None
    entry = table.get(str(limit), table.get("default"))
    column = "sdk" if os.environ.get("CLAUDE_CODE_ENTRYPOINT", "").startswith("sdk") else "repl"
    return entry.get(column) if entry else None


def summary_fraction(limit):
    """The summary buffer fraction Claude Code compacts with, from its cached flags in
    $CLAUDE_CONFIG_DIR/.claude.json (else ~/.claude.json), key cachedGrowthBookFeatures: the
    tengu_amber_moleskin table, then the scalar tengu_amber_rokovoko, then
    DEFAULT_SUMMARY_FRACTION. A missing or bad file gives the default. The hook cannot read the
    session's live state, so it reads the same cached flag."""
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~")
    try:
        with open(os.path.join(base, ".claude.json"), "r", encoding="utf-8") as f:
            features = json.load(f)["cachedGrowthBookFeatures"]
        if not isinstance(features, dict):
            return DEFAULT_SUMMARY_FRACTION
    except Exception:
        return DEFAULT_SUMMARY_FRACTION
    f = _flag_table_fraction(features.get("tengu_amber_moleskin"), limit)
    if _fraction_ok(f):
        return f
    f = features.get("tengu_amber_rokovoko")
    return f if _fraction_ok(f) else DEFAULT_SUMMARY_FRACTION


# JS parseFloat's leading number: "80%" is 80. Infinity is out of range anyway, so it is not read.
_LEADING_FLOAT = re.compile(r"\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)")


def _pct_override():
    """CLAUDE_AUTOCOMPACT_PCT_OVERRIDE as a number in (0, 100], else None. Claude Code 2.1.316
    applies it in every session and window, and parses it with parseFloat."""
    m = _LEADING_FLOAT.match(os.environ.get("CLAUDE_AUTOCOMPACT_PCT_OVERRIDE", ""))
    if not m:
        return None
    p = float(m.group(1))
    return p if 0 < p <= 100 else None


def compact_threshold(limit):
    """The context size at which Claude Code compacts a window of `limit` tokens. Mirrors Claude
    Code 2.1.316: effective window E = limit - OUTPUT_RESERVE, summary buffer fraction f, and the
    percent override. The hook cannot read the session's live state, so it reads the same cached
    flag (summary_fraction).

    Claude Code compacts at the second term, min(floor(E * p / 100), E - 13k), when the percent
    override is set. The first term, min(E - round(E * f), E - 13k), is its early-summary
    (precompute) point. The hook takes the lower of the two, since what a precomputed summary
    keeps is not read."""
    eff = limit - OUTPUT_RESERVE
    cap = eff - BUFFER_FLOOR
    threshold = min(eff - math.floor(eff * summary_fraction(limit) + 0.5), cap)  # JS Math.round
    pct = _pct_override()
    if pct is not None:
        threshold = min(threshold, min(math.floor(eff * pct / 100), cap))
    return int(threshold)


_WINDOW_SUFFIX = re.compile(r"(\d+(?:\.\d+)?)([km])", re.I)
WINDOW_MIN = 100_000
WINDOW_MAX = 1_000_000


def window_limit(model=None):
    """The session's auto-compact window: env CLAUDE_CODE_AUTO_COMPACT_WINDOW, then
    modelSettings.<model>.autoCompactWindow, then top-level autoCompactWindow in
    <config dir>/settings.json, then DEFAULT_WINDOW. As in Claude Code 2.1.316, only the env var
    takes a k/m suffix, and a positive env value is clamped to WINDOW_MIN..WINDOW_MAX. A settings
    value counts only as an int in that range. A bad value falls to the next tier."""
    # shortcut: the model's own window is not read, so a model window smaller than every
    # tier makes nudges late and can skip the first one. Upgrade when hook input carries it.
    def parse(v):
        """A settings value: an int in WINDOW_MIN..WINDOW_MAX, else None."""
        if isinstance(v, int) and not isinstance(v, bool) and WINDOW_MIN <= v <= WINDOW_MAX:
            return v
        return None
    env = os.environ.get("CLAUDE_CODE_AUTO_COMPACT_WINDOW", "").strip()
    if re.fullmatch(r"[+-]?\d+", env):  # Python's int() also takes "1_000"
        v = int(env)
    else:
        m = _WINDOW_SUFFIX.fullmatch(env)
        v = int(round(float(m.group(1)) * (1000 if m.group(2).lower() == "k" else 1_000_000))) \
            if m else 0
    if v > 0:
        return max(WINDOW_MIN, min(v, WINDOW_MAX))
    try:
        with open(os.path.join(config_dir(), "settings.json"), "r", encoding="utf-8") as f:
            settings = json.load(f)
    except Exception:
        return DEFAULT_WINDOW
    if not isinstance(settings, dict):
        return DEFAULT_WINDOW
    per_model = settings.get("modelSettings")
    if isinstance(model, str) and isinstance(per_model, dict):
        want = _model_key(model)
        for key in sorted(per_model, key=lambda k: k != model):  # an exact key first
            entry = per_model[key]
            if _model_key(key) == want and isinstance(entry, dict):
                v = parse(entry.get("autoCompactWindow"))
                if v:
                    return v
    return parse(settings.get("autoCompactWindow")) or DEFAULT_WINDOW


def _checkpoint_facts(payload, state):
    """(size, messages) when the context size passed a new checkpoint, else None. Sets state["bucket"]
    when the transcript gave a size."""
    size = overhead = model = None
    with open(payload.get("transcript_path", ""), "r", encoding="utf-8") as f:
        for line in f:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if entry.get("type") != "assistant" or entry.get("isSidechain") is True:
                continue
            msg = entry.get("message") or {}
            u = msg.get("usage")
            if msg.get("model") == "<synthetic>" or not isinstance(u, dict):
                continue
            n = sum(u.get(k) or 0 for k in (
                "input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
            if n > 0:
                # The smallest entry, not the first: a transcript can start with an entry from just before a
                # compaction, which is nearly as large as the threshold.
                overhead = n if overhead is None else min(overhead, n)
                size = n
                model = msg.get("model") or model
    if size is None:
        return None
    # Proxy (record hook-inputs-carry-token-counts): the smallest entry, the first turn or the first after a compaction, is mostly overhead.
    messages = max(size - overhead, 0)
    if messages == 0:
        bucket = -1  # nothing to hand off, even when the room left is zero or negative
    else:
        bucket = sum(1 for c in checkpoints(compact_threshold(window_limit(model)) - overhead)
                     if messages >= c) - 1
    try:
        stored = int(state["bucket"])
    except Exception:
        stored = -1
    state["bucket"] = bucket
    return (size, messages) if bucket > stored else None


def _unflagged_missing(session_id, state):
    """The required sections the session's handoff lacks, when it exists and this mtime was not flagged
    yet (state["sections_mtime"], set here), else []."""
    path = handoff_path(session_id)
    try:
        mtime = os.stat(path).st_mtime_ns
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
    except (OSError, ValueError):  # no handoff, or a byte that is not UTF-8
        return []
    missing = missing_sections(text)
    if not missing or state.get("sections_mtime") == mtime:
        return []
    state["sections_mtime"] = mtime
    return missing


# --- Owner waits (item 17 of decision precompact-handoff) -------------------------------------
# A coordinator's handoff keeps every item waiting on the owner in this session. The Stop nudge
# blocks when the section is missing or empty, or when a refused act with no later success is not
# named in it. A coordinator is a session that holds lease/coordinator; no session tag is read (item 17).
# Cost per Stop with a handoff: one local `git for-each-ref`. A coordinator's Stop adds one parse of the
# transcript and one read of the handoff. No file is written.
OWNER_HEADING = "Waiting on the owner in this session"
OWNER_NAMED_MAX = 5  # the newest unanswered refusals the section must name
OWNER_LABEL_CHARS = 60  # a longer label keeps its head and tail
_OWNER_HEAD = re.compile(r"^##[ \t]+%s[ \t]*$" % re.escape(OWNER_HEADING), re.I | re.M)
_CODE_SPAN = re.compile(r"`+([^`]+)`+")
_LIST_MARK = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_ANY_HEAD = re.compile(r"^#{1,2}[ \t]")
_FENCE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})(.*)$")


def _squash(text):
    return " ".join(str(text).split())


def _short(text):
    """A label's text: `text`, or its head and tail when it is longer than OWNER_LABEL_CHARS."""
    if len(text) <= OWNER_LABEL_CHARS:
        return text
    tail = OWNER_LABEL_CHARS // 3
    return "%s...%s" % (text[:OWNER_LABEL_CHARS - tail - 3], text[-tail:])


def _call_name(name, inp):
    """(answer key, identifier, label) of a tool call. The key tells acts apart: the tool and its whole
    command, path or url; for a tool with none, the tool and its input without `description`. A refused
    merge of PR 12 is then not answered by a success for PR 13. The identifier is the text a handoff
    line must hold to name the act: the whole first line of the command, or the path or url, squashed;
    else the tool name. The label shows the identifier, cut to its head and tail when long."""
    inp = inp if isinstance(inp, dict) else {}
    for field in ("command", "file_path", "path", "url"):
        value = inp.get(field)
        if isinstance(value, str) and value.strip():
            ident = _squash(value.strip().splitlines()[0])
            return (name, value.strip()), ident, "%s `%s`" % (name, _short(ident))
    rest = {k: v for k, v in inp.items() if k != "description"}
    return (name, json.dumps(rest, sort_keys=True, default=str)), name, name


def owner_waits_scan(transcript_path):
    """The unanswered refusals of the transcript as [(identifier, label)], oldest first. A refusal is answered by a later
    success of the same act (see _call_name); a success of another act does not answer it."""
    calls, refused = {}, {}
    with open(transcript_path, "r", encoding="utf-8") as f:
        for line in f:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if not isinstance(entry, dict) or entry.get("isSidechain") is True:
                continue
            message = entry.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, list):
                continue
            for block in content:
                if not isinstance(block, dict):
                    continue
                kind = block.get("type")
                if kind == "tool_use":
                    calls[block.get("id")] = _call_name(str(block.get("name", "")), block.get("input"))
                elif kind == "tool_result" and block.get("tool_use_id") in calls:
                    key, ident, label = calls[block.get("tool_use_id")]
                    failed = block.get("is_error") is True
                    if failed and _refusal_line(block):
                        refused.pop(key, None)  # a repeat refusal is the newest
                        refused[key] = (ident, label)
                    elif not failed:
                        refused.pop(key, None)
    return list(refused.values())


def _owner_lines(text):
    """The lines under the owner-waits heading, up to the next `#` or `##` heading that is not inside a
    fenced code block; None when the heading is missing."""
    head = _OWNER_HEAD.search(text)
    if not head:
        return None
    kept, fence = [], None
    for line in text[head.end():].splitlines():
        found = _FENCE.match(line)
        if fence is None and found:
            fence = found.group(1)
        elif fence is not None and found and found.group(1)[0] == fence[0] \
                and len(found.group(1)) >= len(fence) and not found.group(2).strip():
            fence = None
        elif fence is None and _ANY_HEAD.match(line):
            break
        kept.append(line)
    return kept


def _owner_entries(lines):
    """The names the section holds, each whole: every backtick code span, and every line with its list
    marker and closing punctuation removed. An act is named only when its identifier is one entry, so a
    longer act that holds it as text (`git push` inside `git push --force origin main`) does not name it."""
    entries = set()
    for line in lines:
        entries.update(_squash(span) for span in _CODE_SPAN.findall(line))
        entries.add(_squash(_LIST_MARK.sub("", line)).rstrip(".;:,"))
    entries.discard("")
    return entries


def _holds_coordinator_lease(payload, own_id):
    """Whether this session holds lease/coordinator in the checkout the Stop payload's `cwd` names. False when the lease refs
    cannot be read, so a read that fails never holds a Stop. The holder is compared as lease.holder_id forms it, beside the
    payload's id and `own_id`. Cost: one local `git for-each-ref`."""
    import lease
    import own_session
    session_id = payload.get("session_id", "")
    holders = (lease.holder_id(os.environ, session_id), session_id, own_id)
    return own_session.lease_held_by(payload.get("cwd"), "coordinator", holders) is True


def owner_waits_gap(payload):
    """The block reason when a coordinator's handoff does not keep what waits on the owner, else "".
    "" for an agent's call, a session that is not a coordinator, no handoff, and any read that fails."""
    try:
        if payload.get("agent_id"):
            return ""
        session_id = payload.get("session_id", "")
        path = handoff_path(session_id)
        if not session_id or not os.path.isfile(path):
            return ""
        import override
        # A cloud session's lease names it session_<x>, not the Stop payload's UUID (hooks/guard.py reads the same way).
        if not _holds_coordinator_lease(payload, override.remote_session_id() or session_id):
            return ""
        refused = owner_waits_scan(payload.get("transcript_path", ""))
        with open(path, "r", encoding="utf-8") as f:
            lines = _owner_lines(f.read())
        section = None if lines is None else _squash(" ".join(lines))
        entries = _owner_entries(lines or [])
        problems = []
        if section is None:
            problems.append("It has no `## %s` section." % OWNER_HEADING)
        elif not section:
            problems.append("Its `## %s` section is empty; write `none` when nothing waits." % OWNER_HEADING)
        unnamed = [label for ident, label in refused[-OWNER_NAMED_MAX:] if ident not in entries]
        if unnamed:
            problems.append("The section does not name these refused acts: %s. Name each, with what it "
                            "unblocks, or the act that replaced it. Name each by the whole first line of its command, or "
                            "its path or url, in backticks or alone on its line; a label with `...` is cut short." % "; ".join(unnamed))
        if not problems:
            return ""
        return ("Your handoff at %s must keep every item waiting on the owner in this session. %s Fix it "
                "under step 4 of %s, one line per item, then continue."
                % (path, " ".join(problems), prompt_path()))
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: owner waits error: %s\n" % e)
        return ""


# --- Goal order reminder (step goal-order-not-wait) ---------------------------------------
# At a Stop with no running background command or agent, a line names the earliest PR the handoff's
# `## Goal` cites that is still open and has no lint running. Reminder only: it never blocks and
# never raises, and a read that cannot run says nothing. The PR state is one REST read through
# ci_wake.gh_json (stopped on the hook's silence window, with no total time: decision hang-stop), cached in the nudge state file for GOAL_PR_TTL seconds; a closed or
# merged PR is final and stays cached. A running lint is a `--lane-lint <target>` process in the local
# process table (one `ps`), so a lint in another machine's session is not seen. The walk goes silent
# at the first read that cannot run. run_nudge computes the checkpoint and owner-wait blocks and writes
# the state first.
GOAL_PR_TTL = 300  # seconds an OPEN, NOTPR or UNKNOWN read is reused
GOAL_PR_MAX = 10  # most cited PRs read in one Stop
_GOAL_CITE = re.compile(r"(?<![\w&#])#(\d{1,6})\b")
_LINT_TARGET = re.compile(r"--lane-lint(?:=|\s+)(?!-)(\S+)")


def section_lines(text, name):
    """The body lines of the section whose `#` or `##` heading starts with `name`, up to the next such heading, fenced
    code left out. The line's rest after the name on the heading line counts as its first line. [] when the section is
    absent."""
    head = section_heading(re.escape(name)).search(text) if name else None
    if not head:
        return []
    lines, fence = [], None
    for line in text[head.end():].splitlines():
        found = _FENCE.match(line)
        if found:
            fence = None if fence == found.group(1)[0] else (fence or found.group(1)[0])
            continue
        if fence is None and _ANY_HEAD.match(line):
            break
        if fence is None:
            lines.append(line)
    return lines


def stand_section(names=None):
    """The marker's name for the section that tells the handoff's current state (the one whose name holds the word
    "stand"), or None. `names` is required_sections()'s value, passed by a caller that has read the prompt already."""
    for name in required_sections() if names is None else names:
        if "stand" in name.lower():
            return name
    return None


def goal_cites(text):
    """The PR numbers the handoff's first required section cites as `#NNN`, in order, each once. [] for no
    such section, no cite, or a prompt that names no sections. Fenced code is not read."""
    names = required_sections()  # the marker's first name is the order-setting section; no code copies it
    seen = []
    for line in section_lines(text, names[0]) if names else []:
        for num in _GOAL_CITE.findall(line):
            if int(num) not in seen:
                seen.append(int(num))
    return seen


def _goal_pr_state(number, cwd, cache, now, repo=None, hung=None):
    """OPEN, CLOSED, MERGED, NOTPR (no pull request has the number, such as an issue) or None (unknown)
    for `number`, read from `cache` (the nudge state's "goal_prs") or by one REST read. Sets the
    cache entry, with the head ref and sha and the draft flag of an open PR. A failed read is cached as UNKNOWN for the TTL,
    so a dead network costs one silence window per TTL. A read the hang stop ended sets `hung` (a
    threading.Event) when one is given.
    `repo` ("OWNER/NAME") names the repo to read; with none, gh fills it from GH_REPO or the checkout's remote."""
    entry = cache.get(str(number))
    if isinstance(entry, dict):
        state, at = entry.get("state"), entry.get("at")
        if state in ("CLOSED", "MERGED"):
            return state
        if state in ("OPEN", "UNKNOWN", "NOTPR") and isinstance(at, (int, float)) and 0 <= now - at < GOAL_PR_TTL:
            return None if state == "UNKNOWN" else state
    import ci_wake  # the one home of the PR read
    import git_reads  # the one home of the hook's silence window
    head = {}
    try:
        raw = ci_wake.gh_json(["api", "repos/%s/pulls/%d" % (repo or "{owner}/{repo}", number)], cwd, gone="http 404",
                              hang=git_reads.silence_window())
        state = ci_wake.pr_state(raw)   # a closed or merged PR needs no head fields
        if state == "OPEN":
            pr = ci_wake.pr_fields(raw)
            head = {"ref": pr["headRefName"], "sha": pr["headRefOid"], "draft": pr["isDraft"]}
    except ci_wake.NoPR:
        state = "NOTPR"
    except Exception as e:
        state = "UNKNOWN"
        if hung is not None and isinstance(e, ci_wake.Hung):
            hung.set()
    cache[str(number)] = dict(head, state=state, at=now)
    return None if state == "UNKNOWN" else state


def _lint_targets():
    """What each `--lane-lint <target>` process on this machine names: a set of PR numbers (a target of 1 to
    6 digits) and a set of other targets (a ref or a sha). One `ps`; raises when ps cannot run."""
    import _nowindow  # the one home of a no-window child start, and of the bounded ps read
    out = _nowindow.run_text(["ps", "-axo", "args="])
    if not out or out.startswith(_nowindow.PS_DOWN):  # a ps that ran lists itself, so no output is a failed one
        raise OSError("ps failed")
    numbers, others = set(), set()
    for line in out.splitlines():
        for target in _LINT_TARGET.findall(line):
            target = target.strip("\"'")
            target = target[1:] if target.startswith("#") else target
            if re.fullmatch(r"\d{1,6}", target):
                numbers.add(int(target))
            elif target:
                others.add(target)
    return numbers, others


def _lint_names(number, cache, numbers, others):
    """True when a lint target names PR `number`: its number, its head ref, or a sha prefix (7 to 40 hex
    digits) of its head. A ref or sha target counts as naming a PR whose head the cache does not hold."""
    if number in numbers:
        return True
    entry = cache.get(str(number))
    ref, sha = (entry.get("ref"), entry.get("sha")) if isinstance(entry, dict) else (None, None)
    for target in others:
        if not (isinstance(ref, str) and isinstance(sha, str)):
            return True
        bare = target[len("origin/"):] if target.startswith("origin/") else target
        bare = bare[len("refs/heads/"):] if bare.startswith("refs/heads/") else bare
        if bare == ref or (re.fullmatch(r"[0-9a-fA-F]{7,40}", target) and sha.lower().startswith(target.lower())):
            return True
    return False


def goal_order_line(payload, state, now=None):
    """One reminder line naming the earliest open cited PR with no lint running, or "". "" for an agent's
    call, no handoff, no cite, a live background command or agent, and any read that fails. Sets
    state["goal_prs"], the cache."""
    try:
        if payload.get("agent_id"):
            return ""
        session_id = payload.get("session_id", "")
        path = handoff_path(session_id)
        transcript = payload.get("transcript_path")
        if not session_id or not os.path.isfile(path) or not isinstance(transcript, str) \
                or not os.path.isfile(transcript):
            return ""
        with open(path, "r", encoding="utf-8") as f:
            cites = goal_cites(f.read())[:GOAL_PR_MAX]
        if not cites:
            return ""
        import guard_stream  # the one home of "a background command or agent still runs"
        if guard_stream.background_work_running(transcript):
            return ""
        now = time.time() if now is None else now
        cache = state.get("goal_prs")
        if not isinstance(cache, dict):
            cache = {}
        state["goal_prs"] = cache
        linting = None
        for number in cites:
            found = _goal_pr_state(number, payload.get("cwd"), cache, now)
            if found is None:
                return ""  # an unread PR could hide the earliest: say nothing
            if found != "OPEN":
                continue  # merged, closed, or no PR at all (an issue cite)
            if linting is None:
                linting = _lint_targets()
            if _lint_names(number, cache, *linting):
                continue
            return ("Order check: #%d is the earliest cited PR still open, and no lint is running on it. Lint it or "
                    "merge it before a later item." % number)
        return ""
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: order check error: %s\n" % e)
        return ""


def run_nudge(payload):
    try:
        record_dir(payload.get("session_id", ""), payload.get("cwd"))
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: could not record the dir: %s\n" % e)
    if payload.get("stop_hook_active"):
        return 0
    session_id = payload.get("session_id", "")
    path = os.path.join(config_dir(), "state", "handoff", "%s.nudge.json" % session_id)
    state = {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            state = loaded
    except Exception:
        pass
    before = copy.deepcopy(state)  # goal_order_line sets nested cache entries in place
    facts, missing = None, []
    reason = ""
    try:
        facts = _checkpoint_facts(payload, state)
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: nudge error: %s\n" % e)
    if not facts:  # a checkpoint block already says to rewrite the handoff; the sections wait for the next Stop
        try:
            missing = _unflagged_missing(session_id, state)
        except Exception as e:
            sys.stderr.write("swlshiv_precompaction: nudge error: %s\n" % e)
    try:
        if state != before:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(state, f)
        if facts:
            size, messages = facts
            ensure_handoff_dir(session_id)
            reason = ("Context is about %dk tokens, messages about %dk. Rewrite your handoff at %s now, the "
                      "whole file; never append. Follow step 4 of %s for its sections and their order. "
                      "Then continue."
                      % (size // 1000, messages // 1000, handoff_path(session_id), prompt_path()))
        elif missing:
            reason = ("Your handoff at %s lacks these sections: %s. Rewrite the whole file with each under "
                      "its own ## heading, per step 4 of %s."
                      % (handoff_path(session_id), ", ".join(missing), prompt_path()))
        else:
            reason = ""
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: nudge error: %s\n" % e)
        reason = ""
    owner_reason = owner_waits_gap(payload)
    # The reminder runs last: the blocks and the first state write above are done when its reads
    # start. Only its own cache change needs a second write.
    saved = copy.deepcopy(state)
    goal_line = goal_order_line(payload, state)
    if state != saved:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(state, f)
        except Exception as e:
            sys.stderr.write("swlshiv_precompaction: nudge error: %s\n" % e)
    reasons = [r for r in (reason, owner_reason) if r]
    out = {}
    if reasons:
        out = {"decision": "block", "reason": " ".join(reasons) + " (decision precompact-handoff)"}
    if goal_line:
        out["systemMessage"] = goal_line
    if out:
        print(json.dumps(out))
    return 0


# --- Claude Code compaction check (step cc-update-behavior-diff) -------------------------
# Claude Code is minified: its identifiers change on every build. Each fact below is read from
# an anchor that survives a rename: a setting key, an env var name, a flag name, a property
# name. A minified identifier is only followed to its `IDENT=<number>` declaration. Raw byte
# search steps over comment openers, template literals and quotes without parsing them.
CC_BASELINE = os.path.join("hooks", "cc_compaction_baseline.json")
CC_CACHE_NAME = "cc-behavior.json"
CC_MAX_LINE = 240
CC_CACHE_PATHS = 8
CC_SETTINGS_KEYS = ("idleCompaction", "autoCompactWindow", "autoCompactEnabled",
                    "precomputeCompactionEnabled")
CC_ENV_VARS = ("CLAUDE_AUTOCOMPACT_PCT_OVERRIDE", "CLAUDE_CODE_AUTO_COMPACT_WINDOW")
CC_TAIL = (". Name this under Input Needed in your report. Read: decision precompact-handoff, "
           "item 12; step cc-update-behavior-diff.")
_CC_IDENT = rb"[A-Za-z_$][\w$]*"
_CC_NUMBER = re.compile(rb"(\d+(?:\.\d+)?|\.\d+)(?=[;,)])")
_CC_WORD = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_$")


def _cc_hits(blob, needle):
    """Offsets of each occurrence of `needle`, by plain byte search."""
    pos = blob.find(needle)
    while pos >= 0:
        yield pos
        pos = blob.find(needle, pos + 1)


def _cc_same(values):
    """The one value all sightings agree on, else "unknown": a split reading is no fact."""
    values = list(values)
    return values[0] if values and all(v == values[0] for v in values) else "unknown"


_CC_DECLARED = re.compile(rb"(?:^|[^\w$.])(?:var|let|const)\s+$")


def _cc_assigned(blob, ident, anchor):
    """The number `ident` is declared with, `var|let|const IDENT=<number>` or `,IDENT=<number>`,
    read from its own declaration: the nearest one before `anchor`, else the nearest after it
    (a var can be hoisted). Minified names repeat across scopes, and a bare `IDENT=7` is an
    assignment, not a declaration. Both are skipped. "unknown" when no declaration is found."""
    head = ident + b"="
    before = after = None
    for pos in _cc_hits(blob, head):
        lead = blob[max(0, pos - 16):pos]
        m = _CC_NUMBER.match(blob, pos + len(head))
        if not m or not (lead.endswith(b",") or _CC_DECLARED.search(lead)):
            continue
        value = float(m.group(1)) if b"." in m.group(1) else int(m.group(1))
        if pos < anchor:
            before = value  # the last one seen before the anchor is the nearest
        elif after is None:
            after = value
            break
    return before if before is not None else after if after is not None else "unknown"


def _cc_default(blob, key):
    """The default of a setting read as `("key",!0)` (true) or `("key",!1)` (false)."""
    head = b'"%s",' % key
    seen = [blob[pos + len(head):pos + len(head) + 3] for pos in _cc_hits(blob, head)]
    return _cc_same(s == b"!0)" for s in seen if s in (b"!0)", b"!1)"))


def _cc_ident_args(blob, head):
    """(offset, identifier) for each `<head>IDENT)`, in file order."""
    pattern = re.compile(re.escape(head) + rb"(%s)\)" % _CC_IDENT)
    return [(pos, m.group(1)) for pos, m in ((pos, pattern.match(blob, pos))
                                             for pos in _cc_hits(blob, head)) if m]


def cc_facts(blob):
    """Fact name -> value read from a Claude Code binary, or "unknown" when an anchor is missing
    or its value can not be resolved. blocking_margin and output_reserve are left out when their
    anchors are missing, and cc_version_check compares only the facts the baseline holds."""
    facts = {}
    versions = []
    for pos in _cc_hits(blob, b'VERSION:"'):
        m = re.compile(rb'VERSION:"(\d+\.\d+\.\d+)"').match(blob, pos)
        if m and (pos == 0 or blob[pos - 1] not in _CC_WORD):  # not SEMVER_SPEC_VERSION
            versions.append(m.group(1).decode("ascii"))
    facts["version"] = _cc_same(versions)
    facts["idle_compaction_default"] = _cc_default(blob, b"idleCompaction")
    facts["auto_compact_enabled_default"] = _cc_default(blob, b"autoCompactEnabled")
    # A schema entry is `key:()=>NAME`. `key:()=>e.options.key` is a state object, not the schema.
    schema = []
    for key in CC_SETTINGS_KEYS:
        head = key.encode("ascii") + b":()=>"
        entry = re.compile(rb"%s(?![\w$.])" % _CC_IDENT)
        if any((pos == 0 or blob[pos - 1] not in _CC_WORD) and entry.match(blob, pos + len(head))
               for pos in _cc_hits(blob, head)):
            schema.append(key)
    facts["settings_keys"] = sorted(schema) or "unknown"
    # An env var is read in code as `process.env.NAME` or `ident.NAME`, not as a bare string.
    read = []
    for name in CC_ENV_VARS:
        head = b"." + name.encode("ascii")
        if any(pos and blob[pos - 1] in _CC_WORD
               and not (blob[pos + len(head):pos + len(head) + 1] or b"\0")[0] in _CC_WORD
               for pos in _cc_hits(blob, head)):
            read.append(name)
    facts["env_vars"] = sorted(read) or "unknown"
    facts["summary_fraction_default"] = _cc_same(
        _cc_assigned(blob, ident, pos)
        for pos, ident in _cc_ident_args(blob, b'"tengu_amber_rokovoko",'))
    # Optional. output_reserve: the identifier that follows `.maxOutputTokens,` and ends in `)`.
    # blocking_margin: the /context buffer is the identifier subtracted in the last `)-IDENT:void 0,`
    # within 2500 bytes before the "autocompact_buffer" id.
    reserves = [_cc_assigned(blob, ident, pos)
                for pos, ident in _cc_ident_args(blob, b".maxOutputTokens,")]
    margins = []
    for pos in _cc_hits(blob, b'id:"autocompact_buffer"'):
        subtracted = re.findall(rb"\)-(%s):void 0," % _CC_IDENT, blob[max(0, pos - 2500):pos])
        if subtracted:
            margins.append(_cc_assigned(blob, subtracted[-1], pos))
    for name, values in (("blocking_margin", margins), ("output_reserve", reserves)):
        value = _cc_same(values)
        if value != "unknown":
            facts[name] = value
    return facts


def _cc_show(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "+".join(value)
    return str(value)


def _cc_line(head, changes):
    """One line of at most CC_MAX_LINE characters. Each change is "name old -> new". A line that cuts the changes ends
    with cut_list's `showing K of N` before the tail. When even the first change does not fit beside that total, the
    first change is cut and ends with "..."; it counts as shown."""
    import cut_list  # inside the function: a hook that lands before its sibling still builds its digest, and the caller fails open
    room = CC_MAX_LINE - len(head) - len(CC_TAIL)
    if len("; ".join(changes)) <= room:
        return head + "; ".join(changes) + CC_TAIL
    shown = []
    for change in changes:
        if len("; ".join(shown + [change, cut_list.total_line(len(shown) + 1, len(changes))])) > room:
            break
        shown.append(change)
    if shown:
        return head + "; ".join(shown + [cut_list.total_line(len(shown), len(changes))]) + CC_TAIL
    total = cut_list.total_line(1, len(changes))
    keep = max(0, room - len("; ") - len(total) - len("..."))
    return head + changes[0][:keep] + "...; " + total + CC_TAIL


def cc_version_check(env=None, config=None):
    """The one line to print about the installed Claude Code, or "". It starts no process. The
    binary at env CLAUDE_CODE_EXECPATH is read once per new binary (path, size, mtime). When that
    variable is missing or its file can not be read, one `claude` lookup on env PATH (never
    os.environ), followed to its real file, stands in for it. The cache,
    <config dir>/cc-behavior.json, holds one entry per binary path (at most CC_CACHE_PATHS), so two
    apps with two paths do not evict each other. A fact that differs from the baseline
    (CC_BASELINE) prints one line. A baseline that can not be read raises before anything is
    written, so the next start reads the binary again. A binary that can not be read or found prints one
    "unknown" line per version. With neither CLAUDE_CODE_EXECPATH nor AI_AGENT set, this is no
    Claude Code session: "". The `version` fact alone is not a change; "unknown" on one side
    only is."""
    env = os.environ if env is None else env
    config = config or config_dir()
    cache_path = os.path.join(config, CC_CACHE_NAME)
    try:
        with open(cache_path, "r", encoding="utf-8") as f:
            cache = json.load(f)
        if not isinstance(cache, dict):
            cache = {}
    except (OSError, ValueError):
        cache = {}
    entries = cache.get("paths") if isinstance(cache.get("paths"), dict) else {}

    def save(data):
        os.makedirs(config, exist_ok=True)
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    path = env.get("CLAUDE_CODE_EXECPATH")
    agent = re.search(r"claude-code_(\d+)-(\d+)-(\d+)", env.get("AI_AGENT") or "")
    if not path and not agent:
        return ""
    shown = ".".join(agent.groups()) if agent else "unknown"

    def read_binary(candidate):
        """(blob, key) for a binary not yet in the cache, ("", None) for one that is, or None."""
        try:
            st = os.stat(candidate)
            key = [candidate, st.st_size, st.st_mtime_ns]
            if isinstance(entries.get(candidate), dict) and entries[candidate].get("key") == key:
                return "", None
            with open(candidate, "rb") as f:
                return f.read(), key
        except OSError:
            return None

    found = read_binary(path) if path else None
    on_path = None
    if found is None:
        # Only the injected env's PATH: os.environ would answer for the hook's own session.
        search_path = env.get("PATH")
        on_path = shutil.which("claude", path=search_path) if search_path else None
        if on_path:
            path = os.path.realpath(on_path)  # the cache keys on the file, not on the link
            found = read_binary(path)
    if found is not None and found[1] is None:
        return ""
    if found is None:
        if cache.get("unknown_for") == shown:
            return ""
        save({"paths": entries, "unknown_for": shown})
        return ("Claude Code %s compaction facts are unknown: CLAUDE_CODE_EXECPATH %s and %s%s" % (
            shown, "can not be read" if env.get("CLAUDE_CODE_EXECPATH") else "is not set",
            "the claude on PATH can not be read" if on_path else "no claude on PATH",
            CC_TAIL))[:CC_MAX_LINE]
    blob, key = found
    facts = cc_facts(blob)
    with open(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", CC_BASELINE),
              encoding="utf-8") as f:
        base = json.load(f)
    changes = []
    for name, old in base["facts"].items():
        new = facts.get(name, "unknown")
        if name != "version" and old != new:
            changes.append("%s %s -> %s" % (name, _cc_show(old), _cc_show(new)))
    entries.pop(path, None)  # a re-seen path moves to the newest place
    entries[path] = {"key": key, "version": facts["version"], "facts": facts}
    for old_path in list(entries)[:-CC_CACHE_PATHS]:
        del entries[old_path]
    save({"paths": entries})
    if not changes:
        return ""
    return _cc_line("Claude Code %s -> %s changed compaction facts: "
                    % (base["version"], facts["version"]), changes)
# --- end of the Claude Code compaction check ---------------------------------------------


def main():
    try:
        raw = sys.stdin.read()
    except Exception:
        raw = ""
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except ValueError:
        payload = {}

    try:
        if "--audit-brief" in sys.argv[1:]:
            return run_audit_brief(payload if isinstance(payload, dict) else {}, sys.argv[1:])
        if "--nudge" in sys.argv[1:]:
            return run_nudge(payload)
        if "--session-end" in sys.argv[1:]:
            return run_session_end(payload)
        if "--reorient" in sys.argv[1:]:
            return run_reorient(payload)
        return run_precompact(payload)
    except Exception as e:
        sys.stderr.write("swlshiv_precompaction: unexpected error: %s\n" % e)
        return 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
