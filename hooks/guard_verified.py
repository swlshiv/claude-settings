"""The guard's verified family: a commit's `Verified:` line cannot claim a check the session's record says did not pass.

guard.py is the only entry point, and it runs `shell_hit(call)` for every shell call, in _FAMILY_MODULES order
(decision guard-split-by-family).

Rule index:

  verified-needs-run
      deny. A `git commit` whose message holds a `Verified:` clause `<command> -> <outcome>`, when the transcript of
      the caller (an agent's own for an agent's call) shows that command, in the commit's folder, refused or still
      running while the outcome claims a pass or a fail, or failed while the outcome claims a pass. A command is equal
      to a run once `cd`, the wrappers, `python3`, the checkout prefix and redirects are dropped; a list of commands is
      split only when the record holds each piece. A later call that names the check, or a later result that names its
      file with a verdict word, makes the state unknown. What the record cannot prove passes, and so does a check the
      commit's own call runs. An override lifts it. (decision verified-needs-run, a Verified line rests on a run that
      ended)

Cost: a shell call with no `commit` and no `Verified:` or message-file flag costs a text test. A commit with no claim
reads at most its message file. A commit with a claim reads the transcript once, from its last compaction. No process
starts and nothing is written but a refusal's guard.log line.
"""
# INSTALL_ID = "uninstalled"
import os
import re
import sys

import own_session
from guard_checkout import AGENT_ID
from guard_cite import _read_message
from guard_core import (
    _absolute, _segment_git_c_target, basename, dirs_before_segments, own_heredoc_bodies, heredoc_heads, refuse,
    segment_tokens, shell_abs, split_segments, strip_heredoc_bodies, strip_redirections, transcript_module,
    without_closers,
)
from guard_merge import _notice_text, _readable_commit_message, _result_text, _started_in_background, git_call_of
from guard_send_verdict import run_words
from shared_names import SHELL_TOOLS

RULE = "verified-needs-run"
START = "Rule (Git): this commit's Verified line names `%s`, and "
STATES = {
    "refused": "this session's last try of it was refused, so it never ran. ",
    "running": "it still runs in the background, so it has no verdict yet. ",
    "failed": "its last run in this session failed, while the line says it passed. ",
}
CITE = "(decision verified-needs-run, a Verified line rests on a run that ended)"
REMEDY = ("Remedy: run the check, read its verdict, then commit with a line that says what it gave. If no run is "
          "possible here, write `Verified: none: <reason>`. ")
RUNNING_REMEDY = ("Remedy: wait for its end notice, read its verdict, then commit. To commit now, name only the checks "
                  "that ended, or write `Verified: none: <reason>`. ")

MESSAGE_FILE_FLAG = re.compile(r"(?<!\S)(?:--file\b|-[A-Za-z]*F)")
# A quoted run is matched first, so an arrow or a semicolon inside it cuts nothing; a lone quote matches no run.
CUT = re.compile(r""""(?:\\.|[^"\\])*"|'[^'\n]*'|(->|;)""")
# An outcome claims a verdict when it opens with one. "refused", "not run" or "unknown" opens with none.
VERDICT = re.compile(r"\W*(?:pass|ok\b|okay\b|clean\b|green\b|fail|red\b|\d+\s+(?:of\s+\d+|passed|failed|wrong)\b)",
                     re.I)
PASS = re.compile(r"\W*(?:pass|passed|passes|ok|clean|green|\d+\s+passed|(\d+)\s+of\s+\1)\b", re.I)
NOT_PASS = re.compile(r"\b(?:fail\w*|red|wrong|errors?|refused)\b", re.I)
RESULT_VERDICT = re.compile(r"\b(?:pass(?:ed|es)?|fail(?:ed|s|ure)?|ok|green|clean)\b", re.I)
CHECK_FILE = re.compile(r"[\w.-]+\.(?:py|sh|js|mjs|cjs|ts|ps1|rb|go|swift)")
BARE_WORD = re.compile(r"[a-z][a-z0-9]*")
BIN_PREFIX = re.compile(r"^(?:\S*/)?\.claude/bin/")
MOVES = ("cd", "pushd", "popd")


def _segments(command):
    """(segments, ends) of a command, its data heredoc bodies dropped."""
    ends = []
    return split_segments(strip_heredoc_bodies(command), ends), ends


def _same_folder(folder):
    return os.path.normcase(os.path.normpath(folder)) if folder else None


def _key(segment, folder):
    """(key, moves): the words that name the check a segment runs, or None for a segment that runs none, and True for a
    `cd`. The key drops the wrappers, `python3`, the ~/.claude/bin/ and checkout prefixes and redirects; a `VAR=value`
    stays in it."""
    tokens = segment_tokens(strip_redirections(segment))
    if tokens is None:
        return (segment.strip(),), False
    assignments, words = run_words(without_closers(tokens))
    if not words:
        return None, False
    words = [words[0].lstrip("(")] + words[1:]
    if words[0] in MOVES:
        return None, True
    if len(words) > 1 and basename(words[0]) in ("python", "python3") and not words[1].startswith("-"):
        words = words[1:]
    prefix = folder.rstrip("/") + "/" if folder else ""
    cut = []
    for word in words:
        word = BIN_PREFIX.sub("", word)
        if prefix and word.startswith(prefix):
            word = word[len(prefix):]
        cut.append(word[2:] if word.startswith("./") else word)
    return (tuple(sorted(assignments)), tuple(cut)), False


def _checks(command, cwd):
    """(checks, text): `(key, folder)` of each segment of `command` that runs something, and the command less its commit
    segments, so a commit message never counts as naming a check."""
    segments, ends = _segments(command)
    checks, named = [], []
    for segment, (folder, _) in zip(segments, dirs_before_segments(segments, cwd, ends)):
        if not segment.strip():
            continue
        call = git_call_of(segment)
        if call is not None and call[0] == "commit":
            checks.append((None, None))
            continue
        named.append(segment)
        key, moves = _key(segment, folder)
        if key is not None and not moves:
            checks.append((key, _same_folder(folder)))
    return checks, " ".join(" ".join(named).split())


def _file_of(key):
    """The base name of the check's own file, or None for a check such as `npm run x`."""
    for word in key[1] if len(key) == 2 else ():
        name = basename(word.split("::")[0])
        if CHECK_FILE.fullmatch(name):
            return name
    return None


def _holds(text, words):
    return re.search(r"(?<![\w.-])%s(?!:?[\w-])" % re.escape(words), text, re.I) is not None


class _Record:
    """The newest state of each `(key, folder)` run: `states` maps it to `[status, order]`, `jobs` maps a background
    job's output path to what it runs."""

    def __init__(self):
        self.states, self.jobs, self.order = {}, {}, 0

    def set(self, run, status):
        self.order += 1
        self.states[run] = [status, self.order]

    def refused(self, run):
        """A refused try keeps an earlier run that ended or still runs: the claim is judged on that run."""
        if self.states.get(run, ["unknown"])[0] in ("unknown", "refused"):
            self.set(run, "refused")

    def clear(self, named):
        """Turns each refused, failed or running state whose key `named` accepts into unknown."""
        for run, state in self.states.items():
            if state[0] in ("refused", "failed", "running") and named(run[0]):
                state[0] = "unknown"

    def end(self, ids, status):
        """Ends the background jobs whose output path or task id is in `ids`."""
        for path in [p for p in self.jobs if p in ids or basename(p).split(".")[0] in ids]:
            for run, order, sole in self.jobs.pop(path):
                if self.states.get(run, [None, None])[1] != order:
                    continue   # a newer run of it replaced this job's state
                known = status == "completed" or (status == "failed" and sole)
                self.states[run][0] = ("passed" if status == "completed" else "failed") if known else "unknown"

    def proof(self, text):
        """A later text that names a check's file beside a verdict word: the check may have run another way."""
        if RESULT_VERDICT.search(text):
            self.clear(lambda key: _file_of(key) is not None and _holds(text, _file_of(key)))


def _read_runs(records, skip_id):
    """The _Record of a transcript's records, without the call `skip_id` (the commit that is being judged)."""
    import stall_watch
    from swlshiv_precompaction import _refusal_line
    transcript = transcript_module()
    runs, uses = _Record(), {}
    for rec in records:
        for use in transcript.tool_uses(rec):
            if use.get("id") != skip_id:
                uses[use.get("id")] = (use.get("name"), use.get("input") or {}, rec.get("cwd"))
        note = rec.get("content") if rec.get("type") == "queue-operation" else _notice_text(rec)
        if isinstance(note, str) and note:
            if stall_watch.RESTART_REMINDER in note:
                runs.end(stall_watch.RESTART_TASK.findall(note), "stopped")
            status, path = stall_watch.TASK_STATUS.search(note), stall_watch.NOTICE_OUTPUT.search(note)
            if status:
                runs.proof(note)
            if status and path and status.group(1) in stall_watch.TERMINAL:
                runs.end((path.group(1),), status.group(1))
        for result in transcript.tool_results(rec):
            if result.get("tool_use_id") not in uses:
                continue
            name, tool_input, cwd = uses[result["tool_use_id"]]
            command = str(tool_input.get("command", "")) if name in SHELL_TOOLS else ""
            checks, named = _checks(command, cwd) if command else ([], "")
            found = [check for check in checks if check[0] is not None]
            text = _result_text(result)
            refusal = _refusal_line(result)
            if refusal and not refusal.startswith("PostToolUse:"):
                for run in found:
                    runs.refused(run)
                continue
            stopped = stall_watch.STOPPED.match(text)
            if stopped:
                runs.end((stopped.group(1),), "stopped")
            if named:
                runs.clear(lambda key: _holds(named, _file_of(key) or " ".join(key[-1])))
            runs.proof(text)
            sole = len(checks) == 1
            started = stall_watch.RESULT_PATH.search(text) if command and _started_in_background(
                tool_input, rec, text) else None
            for run in found:
                if started:
                    runs.set(run, "running")
                    runs.jobs.setdefault(started.group(1), []).append((run, runs.order, sole))
                elif result.get("is_error") is not True and not refusal:
                    runs.set(run, "passed")
                else:
                    runs.set(run, "failed" if sole and text.startswith("Exit code") else "unknown")
    return runs


def _messages(call):
    """(message, folder) of each `git commit` of the call whose message the guard can read."""
    ends = []
    segments = split_segments(call.stripped, ends)
    found, heads_before = [], 0
    for number, (segment, (where, _)) in enumerate(zip(segments, dirs_before_segments(segments, call.cwd, ends))):
        before, heads_before = heads_before, heads_before + len(heredoc_heads(segment)[0])
        git = git_call_of(segment)
        if git is None or git[0] != "commit":
            continue
        target = _segment_git_c_target(segment_tokens(segment) or [])
        folder = _absolute(target, where) if target else where

        def read(path, number=number, folder=folder):
            full = shell_abs(path, folder)
            if not full or any(os.path.basename(full) in earlier for earlier in segments[:number]):
                return None   # an earlier segment may write it, so the text on disk is not what git reads
            return _read_message(full, whole=True)

        bodies = own_heredoc_bodies(segment, call.raw, before) if "<<" in segment else ()
        message = _readable_commit_message(git[1], bodies, read)
        if message is not None:
            found.append((message, folder))
    return found


def _split(text, mark):
    """`text` cut at each `mark` that no quoted run holds."""
    parts, start = [], 0
    for match in CUT.finditer(text):
        if match.group(1) == mark:
            parts.append(text[start:match.start()])
            start = match.end()
    return parts + [text[start:]]


def _claims(message):
    """(command, outcome) of each clause with an arrow on a `Verified:` line. `Verified: none:` claims no run."""
    found = []
    for line in message.split("\n"):
        line = line.strip()
        if not line.startswith("Verified:"):
            continue
        value = line[len("Verified:"):].strip()
        if value.lower().startswith("none"):
            continue
        for clause in _split(value, ";"):
            parts = _split(clause, "->")
            if len(parts) > 1 and parts[0].strip(" `"):
                found.append((parts[0].strip(" `"), "->".join(parts[1:]).strip(" `")))
    return found


def _runs_of(command, folder, states):
    """(key, the states' runs) that the claimed `command` names in any folder, `(None, [])` for a claim that is not one
    command. A claim of bare words may name a program spelled with hyphens (`cheap lints`, `cheap-lints`)."""
    checks = [check for check in _checks(command, folder)[0] if check[0] is not None]
    if len(checks) != 1:
        return None, []
    key = checks[0][0]
    found = [run for run in states if run[0] == key]
    words = command.split()
    if not found and len(words) > 1 and all(BARE_WORD.fullmatch(word) for word in words):
        program = "-".join(words)
        found = [run for run in states if len(run[0]) == 2 and basename(run[0][1][0]) == program]
    return checks[0], found


def _judge(command, outcome, folder, states, own):
    """The state that contradicts the claim of `command`, else None."""
    check, found = _runs_of(command, folder, states)
    if check is None:
        return None
    here = [run for run in found if run[1] is not None and run[1] == check[1]]
    ran_here = {key for key, _ in own}   # a check the commit's own call runs passes: its end is not yet known
    if not here or any(run[0] in ran_here for run in here):
        return None
    status = max((states[run] for run in here), key=lambda state: state[1])[0]
    claims_pass = PASS.match(outcome) is not None and NOT_PASS.search(outcome) is None
    if status in ("refused", "running") and (claims_pass or VERDICT.match(outcome)):
        return status
    return "failed" if status == "failed" and claims_pass else None


def _pieces(command, folder, states):
    """A comma or "and" list as its commands, when the record holds each one, else the command whole."""
    pieces = [piece for piece in re.split(r",\s*(?:and\s+)?|\s+and\s+", command) if piece]
    if len(pieces) > 1 and all(_runs_of(piece, folder, states)[1] for piece in pieces):
        return pieces
    return [command]


def _transcript_path(payload):
    """The caller's transcript: an agent's own for its call, in subagents/ or a Workflow run's folder."""
    path, agent = payload.get("transcript_path"), payload.get("agent_id")
    if not path or not agent or not AGENT_ID.match(str(agent)):
        return path
    own = own_session.agent_transcript_path(path, str(agent))
    if os.path.isfile(own):
        return own
    name = os.path.basename(own)
    return next((found for found in own_session.workflow_agent_transcripts(path) if os.path.basename(found) == name),
                own)


def shell_hit(call):
    """Refuse a commit whose Verified line the caller's own record contradicts. See the rule index."""
    raw = call.raw
    if "commit" not in raw or ("Verified:" not in raw and not MESSAGE_FILE_FLAG.search(raw)):
        return
    claims = [(command, outcome, folder) for message, folder in _messages(call)
              for command, outcome in _claims(message)]
    path = _transcript_path(call.payload) if claims else None
    if not path:
        return
    try:
        records = transcript_module().read_transcript_tail_counted(path)[0]
    except (OSError, UnicodeDecodeError) as exc:
        print("%s check unknown: transcript unreadable (%s)" % (RULE, exc.__class__.__name__), file=sys.stderr)
        return
    states = _read_runs(records, call.payload.get("tool_use_id")).states
    own = [check for check in _checks(raw, call.cwd)[0] if check[0] is not None]
    for command, outcome, folder in claims:
        for piece in _pieces(command, folder, states):
            status = _judge(piece, outcome, folder, states, own)
            if status:
                refuse(call.tool, "deny", "verified-needs-run", (START % piece) + STATES[status]
                       + (RUNNING_REMEDY if status == "running" else REMEDY) + CITE, piece)
