#!/usr/bin/env python3
"""The parser and matcher of the search-claim guard (rule search-claim-matches-search, decision of the same name).

lint/report_guard.py calls this at Stop. A reply line `Sheet check: <words searched> -> <lines found or none>` claims a
search ran. This module reads the session's tool calls and says which claims rest on one:

- sheet_check_claim(body): the claim a reply line makes, or None. A template line (`<words>` placeholders) and a line
  with no arrow make none.
- searches(records): each search call in `records` that ran and did not fail, as a Search.
- backed(claim, found): True when a Search holds each word of every term of the claim and covers the open sheet.
- every_state_pr_search(claim, found): True when a Search lists pull requests in every state with the claim's words.

A search is a Grep call, a whole Read, or a shell grep (grep, egrep, fgrep, rg, ag, git grep, git log -S/-G/--grep,
Select-String, findstr). A compound command is cut into segments first (hooks/guard_core.py split_segments, the one
quote-aware cutter), and the path of a search may sit in a segment before it: `git show <ref>:<file> | grep -n x`.
A grep that exits 1 found nothing, a valid none. Exit 2 and a failed call back nothing.

Cost: no file read here. The caller holds the records. A shell command is split and tokenised once, and only for a
reply that carries a Sheet check line or asks a question that says none.
"""
import fnmatch
import os
import re
from collections import namedtuple

from _transcript import result_text, tool_results, tool_uses

# One search: `words` is the set of word stems its pattern holds (None for a whole Read, which holds every word), `sheet`
# says its path covers the open sheet, `pr_all` says it lists pull requests in every state, `lenient` says an exit code 1
# is a valid none (a grep).
Search = namedtuple("Search", "words sheet pr_all lenient")
# A claim: the line, each term as a set of word stems, and whether the line's result says none.
Claim = namedtuple("Claim", "line terms none")

SHEET_LINE_RE = re.compile(
    r"^[ \t]*(?:(?:[-*+]|\d+[.)])[ \t]+)?(?:\*\*|__)?Sheet check(?:\*\*|__)?:(?:\*\*|__)?[ \t]*(?P<rest>\S.*)$", re.I)
PLACEHOLDER_RE = re.compile(r"<[^<>\n]+>")
ARROW_RE = re.compile(r"->|→|=>")
TERM_SPLIT_RE = re.compile(r"[,;|]|\s/\s|\b(?:and|or)\b", re.I)
NONE_RESULT_RE = re.compile(r"^\W*(?:none|no\b|nothing|0\b|zero)", re.I)
STOP_WORDS = frozenset(("a", "an", "the", "of", "for", "in", "on", "to", "any", "by", "at", "with", "is", "are"))
# The open sheet is a file in the ledger folder, `ledger/<repo>-open-work.md`, read from its branch (`<ref>:ledger/...`) or
# from a worktree. A search covers it only when the search itself reads that file or the ledger folder: in its own path
# arguments, or, for a grep that reads a pipe, in an earlier segment of the same pipeline. A ledger word elsewhere in the
# command, or a path that only holds the word, covers nothing.
SHEET_FILE_RE = re.compile(r"(?:^|[/\\:])ledger[/\\][^/\\\s:]*open-work[^/\\\s:]*\.md\b", re.I)
SHEET_DIR_RE = re.compile(r"(?:^|[/\\])ledger[/\\]?$", re.I)

GREP_NAMES = frozenset(("grep", "egrep", "fgrep", "zgrep", "rg", "ag", "ack"))
GREP_VALUE_FLAGS = frozenset((
    "-f", "--file", "-m", "--max-count", "-A", "-B", "-C", "--after-context", "--before-context", "--context",
    "--include", "--exclude", "--exclude-dir", "-g", "--glob", "-t", "--type", "-T", "--type-not", "-d", "-D",
    "--max-depth", "--threads", "-j", "--max-filesize"))
GREP_SHORT_VALUE = "fmABCgtTdDj"
PS_NAMES = frozenset(("select-string", "sls"))
PS_VALUE_FLAGS = frozenset(("-path", "-literalpath", "-inputobject", "-include", "-exclude", "-context", "-encoding",
                            "-culture"))
FAILED_LINE_RE = re.compile(
    r"(?m)^(?:fatal:|(?:grep|rg|git|findstr|ag|ack): .*(?:No such file|cannot open|not found|does not exist))", re.I)
EXIT_RE = re.compile(r"\s*Exit code (\d+)")


def stem(word):
    """The word in lower case with one trailing s dropped, so "queues" and "queue" are one word."""
    word = word.lower()
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def words_of(text, drop_stop=False):
    """The word stems of `text`."""
    return frozenset(stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if not (drop_stop and w in STOP_WORDS))


def pattern_words(pattern):
    """The word stems a search pattern holds, ignoring case. An escape such as \\s, \\b or \\| and a regex dot are gaps
    between words, so `merge\\s+queue`, `merge.queue`, `merge[ -]queue` and `merge\\|queue` each hold merge and queue. A
    bracket pair of one letter in two cases ([Mm]) reads as the letter."""
    text = re.sub(r"\[([^\]\s_.-]{2})\]", lambda m: m.group(1)[0], pattern)
    return words_of(re.sub(r"\\[A-Za-z|.]", " ", text))


def sheet_check_claim(body):
    """The Claim a reply line makes, or None when the line is no claim. `body` is one prose row. A claim starts the line
    (a bullet or bold marks may come first) with `Sheet check:` and holds an arrow. A line with a <placeholder> is the
    form itself, and a line with no arrow or no word before it names no search."""
    found = SHEET_LINE_RE.match(body)
    if not found or PLACEHOLDER_RE.search(found.group("rest")):
        return None
    parts = ARROW_RE.split(found.group("rest"), maxsplit=1)
    if len(parts) != 2:
        return None
    terms = [t for t in (words_of(piece, True) for piece in TERM_SPLIT_RE.split(parts[0].replace("`", ""))) if t]
    if not terms:
        return None
    return Claim(body.strip(), terms, bool(NONE_RESULT_RE.match(parts[1].strip("*_ \t"))))


def _split_args(args, value_flags, pattern_flags, short_value, short_pattern):
    """(patterns, others) of a grep-like call's arguments. `others` holds the paths, refs and flag values: what the
    search covers. The first word that is no flag is the pattern when no -e style flag gave one."""
    patterns, others, positional = [], [], []
    ended = False
    i = 0
    while i < len(args):
        arg = args[i]
        if ended or not arg.startswith("-") or arg == "-":
            positional.append(arg)
        elif arg == "--":
            ended = True
        else:
            name, eq, value = arg.partition("=")
            takes_next = False
            if name in pattern_flags or (re.fullmatch(r"-[A-Za-z]+", arg) and arg[-1] in short_pattern):
                if eq:
                    patterns.append(value)
                else:
                    takes_next = True
                    if i + 1 < len(args):
                        patterns.append(args[i + 1])
            elif not eq and (name in value_flags or (re.fullmatch(r"-[A-Za-z]+", arg) and arg[-1] in short_value)):
                takes_next = True
                if i + 1 < len(args):
                    others.append(args[i + 1])
            else:
                others.append(arg)
            i += 1 if not takes_next else 2
            continue
        i += 1
    if not patterns and positional:
        patterns = [positional.pop(0)]
    return patterns, others, positional


def _grep_parts(args):
    return _split_args(args, GREP_VALUE_FLAGS, ("-e", "--regexp"), GREP_SHORT_VALUE, "e")


def _log_parts(args):
    """(patterns, flag values, paths) of a `git log` call: the -S, -G and --grep values are the patterns, and every other
    word is a path, since a ref and a pathspec both say where the search looks."""
    patterns, others = [], []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("-S", "-G", "--grep") and i + 1 < len(args):
            patterns.append(args[i + 1])
            i += 2
            continue
        if arg.startswith(("-S", "-G")) and len(arg) > 2:
            patterns.append(arg[2:])
        elif arg.startswith("--grep="):
            patterns.append(arg[len("--grep="):])
        else:
            others.append(arg)
        i += 1
    return patterns, [], others


def _ps_parts(args):
    patterns, others, positional = [], [], []
    i = 0
    while i < len(args):
        arg = args[i]
        flag = arg.lower()
        if flag == "-pattern" and i + 1 < len(args):
            patterns.append(args[i + 1])
            i += 2
        elif flag in PS_VALUE_FLAGS and i + 1 < len(args):
            others.append(args[i + 1])
            i += 2
        elif arg.startswith("-") and len(arg) > 1:
            i += 1
        else:
            positional.append(arg)
            i += 1
    if not patterns and positional:
        patterns = [positional.pop(0)]
    return patterns, [], others + positional


def _findstr_parts(args):
    patterns, positional = [], []
    for arg in args:
        low = arg.lower()
        if low.startswith("/c:"):
            patterns.append(arg[3:])
        elif re.fullmatch(r"/[A-Za-z](?::.*)?", arg):
            continue
        else:
            positional.append(arg)
    if not patterns and positional:
        patterns = [positional.pop(0)]
    return patterns, [], positional


def _pr_all_listing(tokens):
    """True when the call is a gh call that lists pull requests in every state."""
    if os.path.basename(tokens[0]).lower() not in ("gh", "gh.exe"):
        return False
    rest = tokens[1:]
    joined = " ".join(rest)
    if rest[:2] == ["pr", "list"]:
        return bool(re.search(r"(?:--state[= ]|-s[= ]?)all\b", joined))
    if rest[:2] == ["search", "prs"]:
        return not re.search(r"(?:--state[= ]|is:)(?:open|closed)\b", joined)
    if rest[:1] == ["api"]:
        return bool(re.search(r"pulls\S*[?&]state=all\b|state=all\S*pulls", joined))
    return False


LEDGER_DIR_IN_PATH_RE = re.compile(r"(?:^|/)ledger/")
SHEET_SAMPLES = ("ledger/claude-settings-open-work.md", "x/ledger/claude-settings-open-work.md")  # files a glob may match


def _glob_reads_sheet(path):
    """True when `path` is a glob under the ledger folder (`ledger/*.md`) that matches a sheet file."""
    path = path.replace("\\", "/")
    return bool(re.search(r"[*?\[]", path) and LEDGER_DIR_IN_PATH_RE.search(path)
                and any(fnmatch.fnmatchcase(sample, path) for sample in SHEET_SAMPLES))


def _names_sheet(paths, directory=True):
    """True when one of `paths` is the open sheet file, a ledger glob that matches it, or, with `directory`, the ledger
    folder that holds it."""
    return any(SHEET_FILE_RE.search(p) or (directory and SHEET_DIR_RE.search(p)) or _glob_reads_sheet(p) for p in paths)


def _segment_hit(segment, tokens, guard_core):
    """(parts, lenient, reads a pipe) when the segment is a search, else None."""
    name = os.path.basename(tokens[0]).lower()
    name = name[:-4] if name.endswith(".exe") else name
    hit = None
    if name in GREP_NAMES:
        hit = (_grep_parts(tokens[1:]), True, True)
    elif name in PS_NAMES:
        hit = (_ps_parts(tokens[1:]), True, True)
    elif name == "findstr":
        hit = (_findstr_parts(tokens[1:]), True, True)
    elif name == "git":
        for sub, args in guard_core.git_calls(segment):
            if sub == "grep":
                hit = (_grep_parts(args), True, False)
            elif sub == "log" and _log_parts(args)[0]:
                hit = (_log_parts(args), False, False)
    return hit


def _tokens(segment, guard_core):
    tokens = guard_core.segment_tokens(segment) or segment.split()
    return [t for i, t in enumerate(tokens) if not (i == 0 and re.fullmatch(r"\w+=\S*", t))] or tokens


def _shell_searches(command):
    """The Search of each search segment of a Bash or PowerShell command, or []. A search covers the sheet only through
    its own path words. A grep with no path reads a pipe, so the segments that feed it count: `git show <ref>:<sheet> |
    grep x`. A segment before an `&&`, a `;` or a line end feeds nothing. The tokenizer reads a backslash as an escape and
    drops it, so a Windows path with backslashes is read again from the segment with its backslashes turned to slashes;
    that second read supplies path words only, never a pattern."""
    import guard_core  # the one quote-aware segment cutter; loads only for a reply that makes a claim
    ends = []
    segments = guard_core.split_segments(command, ends)
    if len(ends) != len(segments):
        ends = [""] * len(segments)
    words, hits = [], []
    for index, segment in enumerate(segments):
        tokens = _tokens(segment, guard_core)
        flat = _tokens(segment.replace("\\", "/"), guard_core) if "\\" in segment else tokens
        words.append(flat)
        if not tokens:
            continue
        hit = _segment_hit(segment, tokens, guard_core)
        if hit and flat is not tokens and flat:
            flat_hit = _segment_hit(str(segment).replace("\\", "/"), flat, guard_core)
            if flat_hit:
                (patterns, values, paths), lenient, reads_pipe = hit
                hit = ((patterns, values, paths + flat_hit[0][2]), lenient, reads_pipe)
        if hit:
            hits.append((index, hit))
        elif _pr_all_listing(tokens):
            hits.append((index, tokens))
    found = []
    for index, hit in hits:
        if isinstance(hit, list):
            found.append(Search(words_of(" ".join(hit)), False, True, False))
            continue
        (patterns, _, paths), lenient, reads_pipe = hit
        if paths or not reads_pipe:
            sheet = _names_sheet(paths)
        else:
            fed = []
            while index > 0 and ends[index - 1] == "|":
                index -= 1
                fed += words[index]
            sheet = _names_sheet(fed, directory=False)
        found.append(Search(frozenset().union(*(pattern_words(p) for p in patterns)), sheet, False, lenient))
    return found


def _calls(use):
    """The Search of one tool_use block: a Grep call, a whole Read, or each search segment of a shell command."""
    name = use.get("name")
    data = use.get("input")
    if not isinstance(data, dict):
        return []
    if name == "Grep":
        return [Search(pattern_words(str(data.get("pattern") or "")),
                       _names_sheet([str(data.get("path") or ""), str(data.get("glob") or "")]), False, True)]
    if name == "Read":
        if data.get("offset") or data.get("limit"):
            return []
        return [Search(None, _names_sheet([str(data.get("file_path") or "")], directory=False), False, True)]
    if name in ("Bash", "PowerShell") and isinstance(data.get("command"), str):
        return _shell_searches(data["command"])
    return []


def _failed(is_error, text, lenient):
    """True when the call did not search. A grep that exits 1 found nothing, a valid none, unless its output says the
    file or ref was missing. Any other error is a failed call, and so is output that says the file was missing."""
    if FAILED_LINE_RE.search(text):
        return True
    if not is_error:
        return False
    found = EXIT_RE.match(text)
    return not (lenient and found and found.group(1) == "1")


def searches(records):
    """The Search of each search call in `records` whose result came back and did not fail."""
    results = {}
    for rec in records:
        for block in tool_results(rec):
            if isinstance(block.get("tool_use_id"), str):
                results[block["tool_use_id"]] = (block.get("is_error") is True, result_text(block))
    found = []
    for rec in records:
        for use in tool_uses(rec):
            if use.get("id") not in results:
                continue
            is_error, text = results[use["id"]]
            for search in _calls(use):
                if not _failed(is_error, text, search.lenient):
                    found.append(search)
    return found


def agent_searches(path):
    """The searches in the agent transcripts beside the session transcript `path` (own_session.agent_transcript_dir, the
    one home of that folder). A folder or a file that cannot be read adds nothing. The caller reads it only for a claim
    that the session's own searches leave unbacked."""
    import own_session  # hooks/own_session.py: the one home of the agent transcript folder
    from _transcript import read_transcript
    folder = own_session.agent_transcript_dir(path)
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".jsonl"))
    except OSError:
        return []
    found = []
    for name in names:
        try:
            found += searches(read_transcript(os.path.join(folder, name)))
        except Exception:
            continue
    return found


def backed(claim, found):
    """True when every term of `claim` has a Search in `found` that covers the open sheet and holds each word of the term."""
    return all(any(s.sheet and not s.pr_all and (s.words is None or term <= s.words) for s in found)
               for term in claim.terms)


def every_state_pr_search(claims, found):
    """True when a Search in `found` lists pull requests in every state and holds each word of a term of one of `claims`."""
    return any(s.pr_all and term <= s.words for s in found if s.words for claim in claims for term in claim.terms)
