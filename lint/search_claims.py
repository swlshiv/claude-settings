#!/usr/bin/env python3
"""The parser and matcher of the search-claim guard (rule search-claim-matches-search, decision of the same name).

lint/report_guard.py calls this at Stop. A reply line `Sheet check: <words searched> -> <lines found or none>` claims a
search ran. This module reads the session's tool calls and says which claims rest on one:

- sheet_check_claim(body): the claim a reply line makes, or None. A template line (`<words>` placeholders) and a line
  with no arrow make none.
- searches(records): each search call in `records` that ran and did not fail, as a Search.
- backed(claim, found): True when a Search holds each word of every term of the claim and covers the open sheet. A claim
  that says none is backed only by an item-search call whose printed last line is `0 hits in <stores> for <words>`.
- every_state_pr_search(claim, found): True when a Search lists pull requests in every state with the claim's words.
- item_stores(repo), search_stores(...), main(argv): the item-search tool (bin/item-search), the one search of the stores
  that hold the repo's items. Its last line is the proof a none rests on.

A search is a Grep call, a whole Read, or a shell grep (grep, egrep, fgrep, rg, ag, git grep, git log -S/-G/--grep,
Select-String, findstr). A compound command is cut into segments first (hooks/guard_core.py split_segments, the one
quote-aware cutter), and the path of a search may sit in a segment before it: `git show <ref>:<file> | grep -n x`.
A grep that exits 1 found nothing, but that backs no none: a grep matches the word as written, so it misses a word form
("prune" and "pruning"). Exit 2 and a failed call back nothing.

Cost of the guard side: no file read here. The caller holds the records. A shell command is split and tokenised once, and
only for a reply that carries a Sheet check line or asks a question that says none. Cost of the tool: one process per
plain search, which reads each file of the stores once (see decision search-claim-matches-search); a --prior-work run adds one
gh read and three git reads, 5 processes with the tool itself (decision check-before-add), and a second read of each store file to
rank the closest records (no process, no file).
"""
import fnmatch
import gzip
import json
import math
import os
import posixpath
import re
import subprocess
import sys
import zlib
from collections import namedtuple

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))  # the layout module sits beside this file
HOOKS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "hooks")  # where guard_core lives; a caller puts it on sys.path
if HOOKS_DIR not in sys.path:
    sys.path.append(HOOKS_DIR)  # last, so no hooks module shadows a lint one; cut_list is the only one read here
import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
import cut_list  # noqa: E402  the one home of a cut list's total line (hooks/cut_list.py)
import layout  # noqa: E402  the one home of where records live (lint/layout.json)
import ruled_store  # noqa: E402  the one home of the reads of the record branch: its refs, steps and ruled store
from _transcript import result_text, tool_results, tool_uses

# One search: `words` is the set of word stems its pattern holds (None for a whole Read, which holds every word), `sheet`
# says its path covers the open sheet, `pr_all` says it lists pull requests in every state, `lenient` says an exit code 1
# is a valid result (a grep). Only an item-search call sets the last two: `roots` is the set of word roots it searched,
# and `zero` says its printed last line was `0 hits`; `stores` is the tuple of store labels that line printed. Only a Search
# with `zero` backs a none. `pr_state` is "open" or "closed" for a pull-request listing of that one state; an open one and a
# closed one together list every state.
# `sources` is (searched, total) from the `sources searched: N/N` line of a `--prior-work` run (None for any other search), and
# `unknown` the labels of the sources that run printed as `unknown: <label> (...)`.
# `hits` is the tuple of paths of the hit lines an item-search printed. `capped` says it printed `(N more hits not shown)`, or a
# --prior-work run printed `showing K of N`: the tool shows at most SHOWN_MAX (PRIOR_HITS_MAX) lines, so `hits` may leave out a hit.
# `closest` is the step id a --prior-work run's last line names as its closest step (`(closest: <id>)`), else None.
# `first_hit` is the id of the first hit line a --prior-work run printed (a file hit's path, a pull request's `#N`, a commit's short
# hash, a branch's name), None when it printed no hit line, and FIRST_HIT_UNSEEN when the output cannot show it (a pipe or redirect cut every hit line, its top is cut, or its first
# line is of no known hit shape).
# `cut` is set only on the mark of a --prior-work run that a pipe cut: the filter text after the `|`. The mark is no search:
# it has no words, roots, stores or sources, so it backs nothing, and a refusal quotes it.
Search = namedtuple("Search", "words sheet pr_all lenient roots zero stores pr_state sources unknown hits capped cut closest first_hit",
                    defaults=(None, False, None, None, None, (), (), False, None, None, None))
# A claim: the line, each term as a set of word stems, and whether the line's result says none.
Claim = namedtuple("Claim", "line terms none")

# Search again, with two more fields after its own, for hooks/guard_inject.py. `literal` is the words a --prior-work run
# searched, in the order its command gave them. `use` is the tool_use id of the call that ran it, set by prior_run_searches.
# `background` is set only on the mark of a --prior-work run whose result is the background-start text: no run read, so it
# backs nothing, and a refusal says to rerun it in the foreground.
Search = namedtuple("Search", Search._fields + ("literal", "use", "background"),
                    defaults=(*Search._field_defaults.values(), (), None, False))

SHEET_LINE_RE = re.compile(
    r"^[ \t]*(?:(?:[-*+]|\d+[.)])[ \t]+)?(?:\*\*|__)?Sheet check(?:\*\*|__)?:(?:\*\*|__)?[ \t]*(?P<rest>\S.*)$", re.I)
CUE_RE = re.compile(r"sheet check(?:\*\*|__)?:|\bno(?:ne)?\b", re.I)  # the cheap first test of a reply or a box: no match, no read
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


ROOT_MIN = 4  # the shortest root: every root has four letters or more, so "need" (never cut to "ne") stays whole and never matches "new"
ROOT_SUFFIXES = ("ing", "ed", "es", "er", "s", "e")
NO_DOUBLE = "aeiou" + "lszf"  # a doubled letter that is the root's own ("call", "pass") is never undone
VOWELS = "aeiou"


def _lost_e(left):
    """True when a suffix cut that left `left` (three letters) took a final e with it: a consonant, a vowel, a consonant
    ("rul" of "ruling", "mak" of "making"), the last not w, x or y."""
    return len(left) == ROOT_MIN - 1 and left[-1] not in VOWELS + "wxy" and left[-2] in VOWELS and left[-3] not in VOWELS


def root(word):
    """The root of `word` in lower case, for a word-form match, of ROOT_MIN letters or more. One suffix of ROOT_SUFFIXES is
    cut when ROOT_MIN letters remain: "prune", "pruned" and "pruning" are "prun". A consonant the suffix doubled is undone
    when ROOT_MIN letters still remain ("planning" is "plan"). A cut of ing or ed that leaves three letters took a final e
    ("ruling" and "ruled" are "rule", "making" is "make"). "need" (cutting ed leaves two letters) and "new" stay whole."""
    word = word.lower()
    for suffix in ROOT_SUFFIXES:
        if not word.endswith(suffix):
            continue
        left = word[:-len(suffix)]
        if len(left) >= ROOT_MIN:
            if suffix != "e" and left[-1] == left[-2] and left[-1] not in NO_DOUBLE and len(left) > ROOT_MIN:
                left = left[:-1]
            return left
        if suffix in ("ing", "ed") and _lost_e(left):
            return left + "e"
    return word


def roots_of(words):
    """The set of roots of `words` (an iterable of words or plural stems)."""
    return frozenset(root(stem(w)) for w in words)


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
        if _rest_search_states(joined) == []:
            return True
        return bool(re.search(r"pulls\S*[?&]state=all\b|state=all\S*pulls", joined))
    return False


def _rest_search_states(joined):
    """The state terms of a `gh api` REST search of pull requests (`search/issues` with is:pr), each as (negation,
    state), or None when `joined` is no such search. No term means every state."""
    if "search/issues" not in joined or not re.search(r"(?:is|type):pr(?![\w-])", joined):
        return None
    return re.findall(r"(-?)\b(?:is|state):(open|closed|merged|unmerged)\b", joined)


def _pr_state_listing(tokens):
    """"open" or "closed" when the call is a `gh pr list`, a `gh search prs` or a REST pull-request search of that one
    state, else None. A `merged` state
    (`--state merged`, `is:merged`) gives None, so it counts toward neither half of an open and closed pair; _pr_all_listing
    still reads a `gh search prs` with no open or closed term, `is:merged` included, as every state."""
    if os.path.basename(tokens[0]).lower() not in ("gh", "gh.exe"):
        return None
    rest = tokens[1:]
    joined = " ".join(rest)
    if rest[:2] == ["pr", "list"]:
        found = re.search(r"(?:--state[= ]|-s[= ]?)(open|closed)(?!\w)", joined)
    elif rest[:2] == ["search", "prs"]:
        found = re.search(r"(?:--state[= ]|is:)(open|closed)(?!\w)", joined)
    elif rest[:1] == ["api"]:
        states = set(_rest_search_states(joined) or ())
        negation, state = states.pop() if len(states) == 1 else ("-", "")
        return state if not negation and state in ("open", "closed") else None
    else:
        return None
    return found.group(1) if found else None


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


class _RawTokens(list):
    """A segment's tokens plus `raw`: the same tokens with their quotes kept, index for index, so a reader can tell a
    quoted `">"` (a word) from an unquoted `>` (a redirect). Only `_item_words` reads it."""
    raw = None


def _tokens(segment, guard_core):
    tokens = guard_core.segment_tokens(segment)
    if not tokens:
        tokens = segment.split()
        raw = None
    else:
        raw = guard_core.raw_tokens(segment, len(tokens))
    start = guard_core.resolve_command(tuple(tokens))  # the one home for wrappers: sudo, env, timeout DURATION
    if start is not None:
        keep = range(start, len(tokens))
    else:
        keep = [i for i, t in enumerate(tokens) if not (i == 0 and re.fullmatch(r"\w+=\S*", t))] or range(len(tokens))
    kept = _RawTokens(tokens[i] for i in keep)
    kept.raw = [raw[i] for i in keep] if raw else None
    return kept


def _shell_searches(command):
    """The Search of each search segment of a Bash or PowerShell command, or []. A search covers the sheet only through
    its own path words. A grep with no path reads a pipe, so the segments that feed it count: `git show <ref>:<sheet> |
    grep x`. A segment before an `&&`, a `;` or a line end feeds nothing. A grep with no path that a --prior-work run feeds is
    that run's filter, not a search of its own. The tokenizer reads a backslash as an escape and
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
        elif _pr_all_listing(tokens) or _pr_state_listing(tokens):
            hits.append((index, tokens))
    found = []
    for index, hit in hits:
        if isinstance(hit, list):
            found.append(Search(words_of(" ".join(hit)), False, _pr_all_listing(hit), False, pr_state=_pr_state_listing(hit)))
            continue
        (patterns, _, paths), lenient, reads_pipe = hit
        if paths or not reads_pipe:
            sheet = _names_sheet(paths)
        else:
            fed, filters = [], False
            while index > 0 and ends[index - 1] == "|":
                index -= 1
                fed += words[index]
                call = _item_call(words[index])
                filters = filters or bool(call and call[1])
            if filters:
                continue
            sheet = _names_sheet(fed, directory=False)
        found.append(Search(frozenset().union(*(pattern_words(p) for p in patterns)), sheet, False, lenient))
    return found


MCP_GITHUB_PREFIXES = ("mcp__github__", "mcp__plugin_github_github__")  # the cloud session's GitHub tools and its own connector's; a pull-request search there stands for gh
MCP_PR_STATE_RE = re.compile(r"(?:state\W+|is:)(?:open|closed)\b")


def _mcp_pr_search(name, data):
    """The Search of a GitHub MCP call that lists or searches pull requests in every state, else []. A search is every
    state unless its text says open or closed. A list is every state only when its state says all (it defaults to open)."""
    low = name.lower()
    if "pull" not in low:
        return []
    text = json.dumps(data, default=str).lower()
    if "search" in low:
        every = not MCP_PR_STATE_RE.search(text)
    elif "list" in low:
        every = bool(re.search(r'"state":\s*"all"', text))
    else:
        return []
    return [Search(words_of(text), False, True, False)] if every else []


def _is_shell(name):
    """True for a tool that runs a shell command. The table loads here and not at the top of this file: lint/report_guard.py
    imports this module before it picks the hooks folder, and an early load would fix that pick on the flat folder."""
    from shared_names import SHELL_TOOLS
    return name in SHELL_TOOLS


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
    if _is_shell(name) and isinstance(data.get("command"), str):
        return _shell_searches(data["command"])
    if isinstance(name, str) and name.startswith(MCP_GITHUB_PREFIXES):
        return _mcp_pr_search(name, data)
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


ITEM_TOOL = "item-search"
IN_FLAG = "--in"  # item-search --in <path> <words>: search that file or folder too, and name it in the stores line
PRIOR_FLAG = "--prior-work"  # item-search --prior-work <words>: also search every source of prior work (decision shared-savings-every-surface)
# The two lines a --prior-work run prints before its last line: `unknown: <source> (<why>)` for a source that could not run
# and `sources searched: N/N`. One home of both shapes, for the printer (prior_report) and the reader (_item_searches).
SOURCES_RE = re.compile(r"^sources searched: (\d+)/(\d+)\r?$", re.M)
UNKNOWN_RE = re.compile(r"^unknown: (?P<label>[^()\r\n]+?)(?: \(.*?\))?\r?$", re.M)
# The last line item-search prints, always: `N hits in <stores> for <words>`, and, when a --prior-work run printed a closest step,
# ` (closest: <id>)` after the words. Read from a line start, so a hit line (`path:line: text`) never reads as one.
ITEM_LAST_RE = re.compile(r"^(?P<count>\d+) hits? in (?P<stores>.+?) for (?P<words>.+?)(?: \(closest: (?P<closest>[^()\r\n]+)\))?\r?$",
                          re.M)  # a result may keep its CR
MORE_HITS_RE = re.compile(r"^\(\d+ more hits not shown\)\r?$", re.M)  # `\r?`: a Windows console ends each line in CRLF
# The total line a --prior-work run prints when it cut its hits (hooks/cut_list.py total_line, the one printer of its shapes).
SHOWN_OF_RE = re.compile(r"^showing \d+ of \d+\r?$", re.M)
# `path:line: text`; the path may hold a drive colon (`C:/x.py:3: t`). A `closest step:` or `closest record:` line is no hit.
HIT_LINE_RE = re.compile(r"^(?!closest (?:step|record): )(?P<path>.+?):\d+: ", re.M)
# What a --prior-work run prints between its sources line and its first hit: the unreadable and unknown lines. The hits end at the
# total line (cut_list.TOTAL_LINE_RE, the home of its shapes).
PRIOR_PREFACE_RE = re.compile(r"^(?:unreadable|unknown): ")
# Readers of the hit lines that prior_sources prints for a pull request, a commit and a branch (_prior_pull_requests, _prior_commits,
# _prior_branches below). A printer and its reader cannot share one format string, so each line shape is written twice, here and at
# its printer; the tests in lint/test_item_search.py PriorWorkTests read a real run's first hit of each shape.
PR_HIT_RE = re.compile(r"^pull request (?P<id>#\d+) ")
COMMIT_HIT_RE = re.compile(r"^commit (?P<id>[0-9a-f]{4,}): ")
BRANCH_HIT_RE = re.compile(r"^branch (?P<id>\S+)$")
FIRST_HIT_UNSEEN = "\n"  # a first hit the output cannot show: no real id holds a line break
PYTHON_NAME_RE = re.compile(r"(?:python[\d.]*|py)(?:\.exe)?$")
PATH_SPLIT_RE = re.compile(r"[\\/]")
# A redirect token: `2>&1`, `>f`, `2>>f`, `>&2`. With no target glued on (`>`, `2>`), the next token is the target.
REDIRECT_RE = re.compile(r"\d*>>?(?P<target>.*)")
# A tail count that keeps the printed last line: `-2`, `-n 2`, `-n2`. A zero count prints nothing.
TAIL_COUNT_RE = re.compile(r"-n?(\d+)")


def _item_words(tokens):
    """The words an item-search segment searches, or None when the segment runs no item-search. The tool may be named by
    path, with a .cmd or .py ending, or after python."""
    call = _item_call(tokens)
    return None if call is None else call[0]


def _item_call(tokens):
    """(words, prior) of an item-search segment, or None when the segment runs no item-search. `prior` says the call has
    the --prior-work flag."""
    if not tokens:
        return None
    # Each token beside its quotes-kept twin: only an unquoted `>` is a redirect, and a plain token list has no twin.
    pairs = list(zip(tokens, getattr(tokens, "raw", None) or tokens))
    name, rest = PATH_SPLIT_RE.split(tokens[0].lower())[-1], pairs[1:]
    if PYTHON_NAME_RE.fullmatch(name):
        while rest and rest[0][0].startswith("-"):
            rest = rest[1:]
        if not rest:
            return None
        name, rest = PATH_SPLIT_RE.split(rest[0][0].lower())[-1], rest[1:]
    if re.sub(r"\.(?:cmd|exe|py)$", "", name) != ITEM_TOOL:
        return None
    words, skip, prior = [], False, False
    for token, raw in rest:
        redirect = REDIRECT_RE.fullmatch(raw)
        if skip:
            skip = False
        elif token == IN_FLAG:
            skip = True  # the next token is a path, not a word
        elif redirect:
            skip = not redirect.group("target")  # a bare `>` or `2>` takes the next token as its target
        elif token == PRIOR_FLAG:
            prior = True
        elif not token.startswith("-"):
            words.append(token)
    return words, prior


def _keeps_last_line(segments, ends, index):
    """True when the output of segment `index` reaches the transcript with its last line intact: it is not piped, or it
    pipes into a `tail` with a count of 1 or more whose own output is not piped on."""
    if ends[index] != "|":
        return True
    if index + 1 >= len(segments) or ends[index + 1] == "|":
        return False
    import guard_core
    tokens = _tokens(segments[index + 1].replace("\\", "/"), guard_core)
    if not tokens or PATH_SPLIT_RE.split(tokens[0].lower())[-1] != "tail":
        return False
    arg = "".join(tokens[1:3]) if tokens[1:2] == ["-n"] else "".join(tokens[1:2])
    count = TAIL_COUNT_RE.fullmatch(arg)
    return bool(count) and int(count.group(1)) >= 1


def _pipe_after(segments, ends, index):
    """The filter text that segment `index` pipes into, its stages joined by `|`, or "" when it is not piped."""
    stages = []
    while ends[index] == "|" and index + 1 < len(segments):
        index += 1
        while index + 1 < len(segments) and not str(segments[index]).strip():  # a line break after the `|`
            index += 1
        stages.append(" ".join(str(segments[index]).split()))
    return " | ".join(stages)


# A redirect of stdout, read on a raw token, so a quoted `">"` is a word; `2>file` and `2>&1` leave stdout in the output.
STDOUT_REDIRECT_RE = re.compile(r"^(?:1|&)?>(?!&[12-])")


def _first_hit(body):
    """The id of the first hit line in `body`, the text a --prior-work run printed before its last line: the text before `:<line>: `
    of a file hit line (a drive path keeps its drive), a pull request's `#N`, a commit's short hash, a branch's name. None when the
    body holds no hit line. FIRST_HIT_UNSEEN when it cannot show the first hit: it holds the run's total line (so it is a run's own
    output) but its first sources line is not before that line (a pipe cut the top), or its first line is of no known hit shape. A
    body with no total line, such as a run read by an older guard, gives the first hit line before its sources line. The caller
    reads None as a first hit not shown when the run was piped or redirected and counted hits: a pipe such as `tail -2`, or a
    redirect then a tail, cut every hit line."""
    lines = [line.rstrip("\r") for line in body.splitlines()]
    total = next((i for i, line in enumerate(lines) if cut_list.TOTAL_LINE_RE.fullmatch(line)), None)
    first = next((i for i, line in enumerate(lines) if SOURCES_RE.match(line)), None)
    if total is not None:
        if first is None or first > total:
            return FIRST_HIT_UNSEEN
        lines = lines[first + 1:total]
    for line in lines:
        if SOURCES_RE.match(line) or PRIOR_PREFACE_RE.match(line) or line.startswith(("closest step: ", "closest record: ")):
            continue
        for shape in (PR_HIT_RE, COMMIT_HIT_RE, BRANCH_HIT_RE):
            named = shape.match(line)
            if named:
                return named.group("id")
        named = HIT_LINE_RE.match(line)
        return named.group("path") if named else FIRST_HIT_UNSEEN
    return None


def _cut_run(pipe):
    """The mark of a --prior-work run that the filter `pipe` cut."""
    return Search(frozenset(), False, False, False, cut=pipe)


def query_words(args):
    """The words a search of `args` matches on: runs of letters and digits in lower case, less the stop words unless they are
    all there is."""
    words = re.findall(r"[a-z0-9]+", " ".join(args).lower())
    return [w for w in words if w not in STOP_WORDS] or words


def _item_searches(command, text):
    """The Search of each item-search call in a shell `command` whose output is `text`. The printed last line of each call
    gives its count and its stores: a store that is the open sheet (or the ledger folder) covers the sheet. The calls and
    the printed lines pair in order; a count that does not pair backs nothing. A --prior-work call counts through any pipe
    whose output holds its sources line and its last line; a pipe that cut either leaves only its mark (_cut_run). Any other
    call whose output goes into a pipe other than `tail -N` backs nothing."""
    import guard_core  # the one quote-aware segment cutter
    ends = []
    segments = guard_core.split_segments(command, ends)
    if len(ends) != len(segments):
        ends = [""] * len(segments)
    calls = []
    for index, segment in enumerate(segments):
        call = _item_call(_tokens(segment.replace("\\", "/"), guard_core))
        if call is None:
            continue
        searched, prior = call
        if prior and searched:
            raw = _tokens(segment.replace("\\", "/"), guard_core).raw or []
            calls.append((searched, prior, _pipe_after(segments, ends, index), any(map(STDOUT_REDIRECT_RE.match, raw))))
        else:
            calls.append((searched, prior, "", False) if _keeps_last_line(segments, ends, index) else None)
    printed, start = [], 0
    for last in ITEM_LAST_RE.finditer(text):  # the hit lines of a call sit between the last line before it and its own
        body = text[start:last.start()]
        hits = tuple(m.group("path").replace("\\", "/") for m in HIT_LINE_RE.finditer(body))
        printed.append((last.group("count"), last.group("stores"), hits, bool(MORE_HITS_RE.search(body) or SHOWN_OF_RE.search(body)),
                        (last.group("closest") or "").strip() or None, _first_hit(body) if int(last.group("count")) else None))
        start = last.end()
    if not calls or len(calls) != len(printed):
        return [_cut_run(call[2]) for call in calls if call and call[2]]
    # Each --prior-work call pairs with the last sources line printed before its last line (the run prints it first and again
    # before the last line, so a pipe that cuts from the top keeps one); a call with none proves nothing.
    sources, at = [], 0
    for last in ITEM_LAST_RE.finditer(text):
        seen = SOURCES_RE.findall(text, at, last.start())
        sources.append(seen[-1] if seen else None)
        at = last.end()
    unknown = tuple(m.group("label").strip() for m in UNKNOWN_RE.finditer(text))
    found = []
    for call, (count, stores, hits, capped, closest, first_hit), source in zip(calls, printed, sources):
        if not call or not call[0]:
            continue
        words, prior, pipe, redirected = call
        if pipe and not source:
            found.append(_cut_run(pipe))
            continue
        if (pipe or redirected) and prior and first_hit is None and int(count):
            first_hit = FIRST_HIT_UNSEEN  # every hit line was cut (`| tail -2`, `> f; tail -2 f`): a whole output prints them
        labels = tuple(w.strip() for w in stores.split(", "))
        run = {"sources": (int(source[0]), int(source[1])), "unknown": unknown} if prior and source else {}
        if run:
            run["literal"] = tuple(query_words(words))
        found.append(Search(words_of(" ".join(words)), _names_sheet(labels), False, False,
                            roots_of(words_of(" ".join(words), True)), int(count) == 0, labels, hits=hits, capped=capped,
                            closest=closest if prior else None, first_hit=first_hit if prior else None, **run))
    return found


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
            data = use.get("input")
            if (_is_shell(use.get("name")) and isinstance(data, dict)
                    and isinstance(data.get("command"), str) and ITEM_TOOL in data["command"]
                    and not _failed(is_error, text, True)):
                # A filter that keeps no line exits 1: that call backs nothing, and its cut mark still names the pipe.
                failed = _failed(is_error, text, False)
                found += [s for s in _item_searches(data["command"], text) if s.cut or not failed]
    return found


def agent_searches(path):
    """The searches in the agent transcripts beside the session transcript `path` (own_session.agent_transcripts, the
    one home of where they are). A folder or a file that cannot be read adds nothing. The caller reads it only for a claim
    that the session's own searches leave unbacked."""
    import own_session  # hooks/own_session.py: the one home of the agent transcript folder
    from _transcript import read_transcript
    found = []
    for agent_path in own_session.agent_transcripts(path):
        try:
            found += searches(read_transcript(agent_path))
        except Exception:
            continue
    return found


PRIOR_USE_MARK, PRIOR_RESULT_MARK = (PRIOR_FLAG + "").encode(), b"sources searched:"  # the bytes a line holds before it is parsed
PRIOR_BACKGROUND_MARK = b"Command running in background with ID"  # a result that names no sources: the run was sent to the background


def _session_head(handle):
    """(session id, start epoch) of the transcript open as `handle`: the sessionId and the timestamp of its first records that
    carry them, read from the file's head. Either is None when no record there has it."""
    from _transcript import parse_utc_timestamp
    session, start = None, None
    handle.seek(0)
    for _ in range(50):
        line = handle.readline()
        if not line:
            break
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if not isinstance(rec, dict):
            continue
        if not session and isinstance(rec.get("sessionId"), str):
            session = rec["sessionId"]
        if start is None and isinstance(rec.get("timestamp"), str):
            start = parse_utc_timestamp(rec["timestamp"])
        if session and start is not None:
            break
    return session, start


def _in_session(rec, session, start):
    """True when the transcript record `rec` is of the session `session` and not older than `start` (epoch). A record with no
    sessionId or no timestamp is not judged on it."""
    from _transcript import parse_utc_timestamp
    if session and isinstance(rec.get("sessionId"), str) and rec["sessionId"] != session:
        return False
    when = parse_utc_timestamp(rec["timestamp"]) if isinstance(rec.get("timestamp"), str) else None
    return not (start is not None and when is not None and when < start)


def prior_run_searches(path, session=""):
    """Yield the Search of each --prior-work run in the transcript at `path`, newest first. A run counts only when its record is
    of the session (`session`, else the id the file's head holds) and no older than the file's first timestamp: a run older than the
    session, or run by another session, backs nothing. The file is read from its end in
    chunks, and a line is parsed only when it holds the flag (a call) or the sources line (a result), so a large transcript costs
    its bytes and no more; a caller that finds a backing run stops reading by ending the loop. A call pairs with its result by
    the tool_use id; a call with no result in the file backs nothing. A result that a pipe cut may hold neither mark, so a piped
    call with no parsed result is yielded as its cut mark, read from the command alone."""
    from _transcript import lines_backwards_of  # the one reader of a transcript's lines, last first
    with open(path, "rb") as handle:  # one open serves the head read and the backward read
        head_session, start = _session_head(handle)
        session = session or head_session
        uses, results = {}, {}
        for line in lines_backwards_of(handle):
            if PRIOR_USE_MARK not in line and PRIOR_RESULT_MARK not in line and PRIOR_BACKGROUND_MARK not in line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if not isinstance(rec, dict) or not _in_session(rec, session, start):
                continue
            fresh = []
            for use in tool_uses(rec):
                data = use.get("input")
                if (_is_shell(use.get("name")) and isinstance(data, dict) and isinstance(data.get("command"), str)
                        and ITEM_TOOL in data["command"] and PRIOR_FLAG in data["command"] and isinstance(use.get("id"), str)):
                    uses[use["id"]] = rec
                    fresh.append(use["id"])
                    if use["id"] not in results:  # its result holds no sources line: a piped run is cut
                        yield from _item_searches(data["command"], "")
            for block in tool_results(rec):
                if isinstance(block.get("tool_use_id"), str):
                    results[block["tool_use_id"]] = rec
                    fresh.append(block["tool_use_id"])
            for tool_id in fresh:
                if tool_id in uses and tool_id in results:
                    pair = [uses.pop(tool_id), results.pop(tool_id)]
                    ran = [s._replace(use=tool_id) for s in searches(pair) if s.sources or s.cut]
                    if not ran and any(BACKGROUND_START in result_text(b) for b in tool_results(pair[1])
                                       if b.get("tool_use_id") == tool_id):
                        ran = [Search(frozenset(), False, False, False, background=True, use=tool_id)]
                    yield from ran


def prior_run_in(path, backs, session="", found=None):
    """True when a --prior-work run in the transcript at `path` backs: `backs(runs)` is true for the runs read so far, newest
    first (the list `found`, when given, which also keeps them for the caller), so the read ends at the first run that backs. A
    file that cannot be opened raises OSError: the caller reads that as unknown, not as no run."""
    found = [] if found is None else found
    runs = prior_run_searches(path, session)
    try:
        for run in runs:
            found.append(run)
            if backs(found):
                return True
    finally:
        runs.close()  # ends the read and closes the file
    return False


def prior_run_in_session(path, backs, session="", found=None):
    """True when `backs` holds for the --prior-work runs of the session transcript at `path`, else for the runs of the agent
    transcripts beside it (own_session.agent_transcript_dir), which are read only then; an agent file that cannot be read adds
    nothing. The session transcript that cannot be opened raises OSError (unknown). `found` collects the runs read."""
    found = [] if found is None else found
    if prior_run_in(path, backs, session, found):
        return True
    import own_session  # hooks/own_session.py: the one home of the agent transcript folder
    folder = own_session.agent_transcript_dir(path)
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".jsonl"))
    except OSError:
        return False
    for name in names:
        try:
            if prior_run_in(os.path.join(folder, name), backs, session, found):
                return True
        except OSError:
            continue
    return False


def _holds(term, search, none=False):
    """True when `search` holds each word of `term`: as written, or, for an item-search call, as a word form. `none`: the
    claim says none, so the search must be no wider than the term: every root the search held is a root of the term. A
    0-hit search of "merge" shows that nothing holds "merge queue"; a 0-hit search of "merge queue" shows nothing about
    "merge". A search with no roots (a grep, a Read) backs no none."""
    if none:
        return bool(search.roots) and search.roots <= roots_of(term)
    return search.words is None or term <= search.words or (search.roots is not None and roots_of(term) <= search.roots)


def backed(claim, found):
    """True when every term of `claim` has a Search in `found` that covers the open sheet and holds each word of the term.
    A claim that says none needs a Search whose printed last line was `0 hits` (item-search) and whose words are no wider
    than the term (_holds): a grep that found nothing matched the word as written and may have missed a word form, so it
    backs no none."""
    return all(any(s.sheet and not s.pr_all and (s.zero or not claim.none) and _holds(term, s, claim.none) for s in found)
               for term in claim.terms)


def covers_sentence(claim, sentence):
    """True when a claim that says none names what `sentence` says none of: each root of one of its terms is a root of a
    word of the sentence. A backed Sheet check none clears the prose none of that term only."""
    have = roots_of(words_of(sentence))
    return claim.none and any(roots_of(term) <= have for term in claim.terms)


def _holds_path(label, path, root=None):
    """True when the hit `path` (as a hit line prints it, repo-relative) lies in the store `label`: the label is `.`, or
    names the path or a folder above it. An absolute label under `root` (the repo folder) is read as repo-relative first,
    as the hit lines print it (_shown_path)."""
    if root and os.path.isabs(label):
        label = _shown_path(label, root)
    folder = posixpath.normpath(label)
    return folder == "." or path == folder or path.startswith(folder.rstrip("/") + "/")


def _tree_holds(folder, wanted, root):
    """True when a file under `folder` (read against `root`, PRUNED_DIRS not entered) has a repo-relative path `wanted` accepts."""
    top = os.path.join(root, folder)
    for here, dirs, names in os.walk(top):
        dirs[:] = [d for d in dirs if d not in PRUNED_DIRS]
        for name in names:
            if wanted(os.path.relpath(os.path.join(here, name), root).replace("\\", "/")):
                return True
    return False


def covers_store(found, wanted, text="", by_hits=False, root=None):
    """True when a Search in `found` is an item-search whose printed stores line holds a store label that `wanted(label)`
    accepts and, when `text` is given, whose words share a root with it (a Check mark is left out of the text). A grep or a Read
    is no item-search and covers nothing here: the check wants the tool's search. With `by_hits`, a label also counts when
    `wanted` accepts the path of a hit line printed from inside it: a folder such as `lint` or `.` that holds tests among
    other files is a test folder when the search's own hits name a test file. A search that printed `(N more hits not shown)`
    may have left such a hit out, so with a `root` (the repo folder) its label is read from the tree instead: a folder that
    holds a file `wanted` accepts."""
    have = roots_of(words_of(CHECK_MARK_RE.sub(" ", text), True))
    for search in found:
        if text and not (search.roots and search.roots & have):
            continue
        for label in search.stores or ():
            label = label.replace("\\", "/")
            if wanted(label):
                return True
            if by_hits and any(_holds_path(label, path, root) and wanted(path) for path in search.hits):
                return True
            if by_hits and search.capped and root and not search.zero and _tree_holds(label, wanted, root):
                return True
    return False


def covers_sheet_file(found, path, gripe=""):
    """True when a Search in `found` is an item-search whose printed stores line names the sheet file at `path` (a store
    with that file's name, any case, or the ledger folder when the sheet sits in a folder named ledger) and, when `gripe`
    (the first line of a gripe, less its Check mark) is given, whose words share a root with it (covers_store)."""
    path = path.replace("\\", "/")
    name = path.rsplit("/", 1)[-1].lower()
    in_ledger = path.rsplit("/", 2)[-2:-1] == ["ledger"]
    return covers_store(found, lambda label: label.rsplit("/", 1)[-1].lower() == name or (in_ledger and SHEET_DIR_RE.search(label)),
                        gripe)


GRIPES_HEADING_RE = re.compile(r"^##[ \t]+Open gripes", re.I)  # a prefix: the sheet's heading goes on, `, not yet planned`
FENCE_RE = re.compile(r"^ {0,3}(```|~~~)")
CHECK_MARK_RE = re.compile(r"\bCheck:[ \t]*(?:new\b|(?:fits|changes)[ \t]+[A-Za-z0-9][\w./-]*)", re.I)


def gripe_bullets(text):
    """The top-level bullets (a line that starts `- `) under the `## Open gripes` heading of a sheet's `text`, to the next
    `## ` heading, as (first line, whole bullet) pairs: the whole bullet adds the indented lines after its first. A
    heading or a bullet inside a fence counts for nothing, and a `###` heading stays inside the section."""
    bullets, inside, fenced = [], False, None
    for line in text.splitlines():
        fence = FENCE_RE.match(line)
        if fenced:
            fenced = None if fence and fence.group(1) == fenced else fenced
            continue
        if fence:
            fenced = fence.group(1)
        elif line.startswith("## "):
            inside = bool(GRIPES_HEADING_RE.match(line))
        elif inside and line.startswith("- ") and line[2:].strip():
            bullets.append([line, line])
        elif inside and bullets and line[:1] in (" ", "\t") and line.strip():
            bullets[-1][1] += "\n" + line
    return [(first, whole) for first, whole in bullets]


def gripe_id(first):
    """The id of a gripe's first line: the words before its first colon, lower case, with bold marks and white space cut. A
    line with no colon, or a colon that opens it, has no id ("")."""
    head, colon, _ = first[2:].partition(":") if first.startswith("- ") else first.partition(":")
    return head.strip("*_` 	").lower() if colon else ""


def added_gripes(before, after):
    """The bullets that `after` adds to the Open gripes section of `before`, in order, as whole bullets. A bullet counts
    by its first line, so a nested line added under an old bullet adds none. A first line that `before` also holds is kept.
    Any other new first line is an add, unless it has the gripe id (gripe_id) of a bullet that `after` no longer holds, in
    which case the two are one gripe reworded. A bullet with a new id, or with no id, is an add even when another bullet
    went away in the same edit."""
    left = [first for first, _ in gripe_bullets(before)]
    new = []
    for first, whole in gripe_bullets(after):
        if first in left:
            left.remove(first)
        else:
            new.append((first, whole))
    fresh = []
    for first, whole in new:
        ident = gripe_id(first)
        gone = next((old for old in left if ident and gripe_id(old) == ident), None)
        if gone is None:
            fresh.append(whole)
        else:
            left.remove(gone)
    return fresh


def every_state_pr_search(claims, found):
    """True when `found` lists pull requests in every state and holds each word of a term of one of `claims`: one listing of
    every state, or one open and one closed listing that each hold the words."""
    return any(_pr_every_state(term, found) for claim in claims for term in claim.terms)


def _pr_every_state(term, found):
    held = [s for s in found if s.words and term <= s.words]
    return any(s.pr_all for s in held) or {"open", "closed"} <= {s.pr_state for s in held}


NONE_FOR_RE = re.compile(r"none\s+found\s+for\s+(?P<words>\S.*)$", re.I)


def none_claim(text):
    """The Claim of a Prior work line's text that reads `none found for <words>`, else None. A `(...)` group is cut from the
    words, an em dash ends them, and they are cut into terms as a Sheet check line cuts them. A bare `none found` names no words, so it makes no claim."""
    found = NONE_FOR_RE.match(text.strip())
    if not found or PLACEHOLDER_RE.search(found.group("words")):
        return None
    import guard_merge  # hooks/guard_merge.py: the one home of the cut of a parenthesised qualifier
    words = guard_merge.cut_prior_work_qualifiers(found.group("words")).split("\u2014", 1)[0]  # an em dash starts a tail
    terms = [t for t in (words_of(piece, True) for piece in TERM_SPLIT_RE.split(words.replace("`", ""))) if t]
    return Claim(text.strip(), terms, True) if terms else None


# The sources of a --prior-work run, each by the label the tool prints on an `unknown:` line. A Prior work line that names a
# source whose run could not read it still stands: the pattern says what such a line holds.
SRC_PULL_REQUESTS, SRC_BRANCHES, SRC_COMMITS, SRC_ROADMAP = "pull requests", "branches", "commit messages", "roadmap ref"
SOURCE_NAMED_BY = {
    SRC_PULL_REQUESTS: re.compile(r"#\d+|\bPRs?\b|pull requests?", re.I),
    SRC_BRANCHES: re.compile(r"\bbranch(?:es)?\b|archive/", re.I),
    SRC_COMMITS: re.compile(r"\bcommits?\b|\b[0-9a-f]{7,40}\b", re.I),
    SRC_ROADMAP: re.compile(r"roadmap|\bsteps?\b", re.I),
}


def _line_names_source(label, line):
    """True when the Prior work line text `line` names the source `label`. A store is named by its own path."""
    named = SOURCE_NAMED_BY.get(label)
    return bool(named.search(line)) if named else label.lower() in line.lower()


# Words a run or a brief holds that name no work: the stop words, joiners and fillers, and the brief's own round marker. A run of
# only these (`--prior-work and`) shares nothing with a brief.
PRIOR_STOP_WORDS = STOP_WORDS | frozenset(("and", "or", "not", "no", "it", "its", "this", "that", "be", "as", "from", "do",
                                           "if", "but", "we", "you", "so", "up", "out", "all", "new", "round"))
PRIOR_STOP_ROOTS = roots_of(PRIOR_STOP_WORDS)
PRIOR_SHARED_MIN = 2  # distinct roots a run's words must share with the text they back; all of them when the text holds fewer


def _work_roots(roots):
    """The roots in `roots` that name work: no stop root, no number, none under three letters."""
    return frozenset(r for r in roots if len(r) >= 3 and not r.isdigit() and r not in PRIOR_STOP_ROOTS)


def _text_roots(text):
    """The work roots of `text`."""
    return _work_roots(roots_of(w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in PRIOR_STOP_WORDS))


# The words of the command a brief tells its agent to run: they say how to search, not what the work is.
COMMAND_WORDS = frozenset(("claude", "bin", "item-search", "prior-work"))


def brief_key_words(text, limit=6):  # time-pinned-ok: a count of words a person reads in one command, no outside timing
    """The first `limit` distinct words of `text` that name work, in reading order, for a ready `--prior-work` command. A word
    qualifies by the same test as _text_roots (no stop word, no number, root of three letters or more)."""
    words = []
    for word in re.findall(r"[a-z][a-z0-9-]*", text.lower()):
        if word in words or word in PRIOR_STOP_WORDS or word in COMMAND_WORDS or not _text_roots(word):
            continue
        words.append(word)
        if len(words) == limit:
            break
    return words


NO_PRIOR_RUN = "this session holds no `bin/item-search --prior-work` run whose result reached the transcript with its sources line"


BACKGROUND_START = "Command running in background with ID"  # the Bash result of a call started with run_in_background
BACKGROUND_GAP = "a `--prior-work` run was started in the background, and its result holds no sources line, so that run backs nothing: rerun it in the foreground with no pipe"


def _naming_cut(gap, found):
    """The refusal sentence `gap`, plus the filter of the first --prior-work run in `found` that a pipe cut, when one was, or
    the background sentence when one of the runs was started in the background."""
    if any(s.background for s in found):
        gap = "%s. %s" % (gap, BACKGROUND_GAP[0].upper() + BACKGROUND_GAP[1:])
    pipe = next((s.cut for s in found if s.cut), None)
    if pipe is None:
        return gap
    return "%s. A `--prior-work` run was piped into `%s`, and no sources line with a last line came back: run it with no pipe" % (
        gap, pipe)


def prior_run_gap(found, words, named=None, min_shared=PRIOR_SHARED_MIN):
    """None when `found` holds a --prior-work run (item-search --prior-work) that backs `words`, else a sentence that names
    what is missing, for the refusal. A run backs when its words share at least `min_shared` distinct roots with `words` (every
    root of `words` when it holds fewer; none at all backs nothing) and its sources all ran: `sources searched: N/N`. `words` is
    the text the run must back, an iterable of words. A run that left a source unknown backs a line only when `named`, the
    line's text, names every source the run printed as unknown (decision shared-savings-every-surface, Read A). A run whose
    lines were cut off or did not pair backs nothing."""
    have = _text_roots(" ".join(words))
    if not have:
        return "the text to back holds no word that names work"
    runs = [s for s in found if s.sources and s.roots]
    if not runs:
        return _naming_cut(NO_PRIOR_RUN, found)
    need = min(min_shared, len(have))
    best = 0
    for s in runs:
        shared = len(_work_roots(s.roots) & have)
        best = max(best, shared)
        if shared < need:
            continue
        searched, total = s.sources
        if total and searched == total:
            return None
        gap = total - searched
        if (named is not None and gap > 0 and len(set(s.unknown)) == gap
                and all(_line_names_source(label, named) for label in s.unknown)):
            return None
        left = ", ".join(sorted(set(s.unknown))) or "%d of %d" % (gap, total)
        return "the run read %d of %d sources (unknown: %s); name each unknown source in the line, or run it where they can be read" % (
            searched, total, left)
    return _naming_cut("no run shares %d of these roots (%s); the best run shares %d. Run `bin/item-search --prior-work` with those words" % (
        need, ", ".join(sorted(have)), best), found)


def prior_run_backs(found, words, named=None, min_shared=PRIOR_SHARED_MIN):
    """True when prior_run_gap finds no gap: a --prior-work run in `found` backs `words`."""
    return prior_run_gap(found, words, named, min_shared) is None


def prior_none_gap(claim, found, brief=None):
    """None when one --prior-work run in `found` backs the none `claim`, else a sentence naming what is missing. The run must
    share, with each term of the none, two distinct roots (every root of a term that holds fewer), and, with the brief's
    roots and the none's own together, at least min(2, the brief's roots) roots: so a one-word none is backed only when the
    run holds that word and the brief holds one root of work. The run must also have shown every hit (not `showing K of N`); the none must name the run's first printed hit, and
    its closest step when its last line names one, each as a whole token (_names_id). `brief` is the spawn's text less its Prior work lines;
    None reads as no brief (the none's own roots then set the minimum)."""
    import guard_merge  # hooks/guard_merge.py: the one home of the cut of a parenthesised qualifier
    terms = [_text_roots(" ".join(term)) for term in claim.terms]
    if not terms or not all(terms):
        return "the none names no word that names work"
    brief_roots = _text_roots(brief or "")
    pool = brief_roots.union(*terms)
    need = min(PRIOR_SHARED_MIN, len(brief_roots) or len(pool))
    runs = [s for s in found if s.sources and s.roots]
    if not runs:
        return _naming_cut(NO_PRIOR_RUN, found)
    problem = ""
    for run in runs:
        roots = _work_roots(run.roots)
        searched, total = run.sources
        if not total or searched != total:
            problem = problem or "the run read %d of %d sources (unknown: %s); a none needs every source read" % (
                searched, total, ", ".join(sorted(set(run.unknown))) or "not named")
            continue
        short = [t for t in terms if len(roots & t) < min(PRIOR_SHARED_MIN, len(t))]
        if short:
            problem = problem or "the run shares too few roots with the term (%s): a term needs %d of its roots in the run" % (
                ", ".join(sorted(short[0])), min(PRIOR_SHARED_MIN, len(short[0])))
            continue
        if len(roots & pool) < need:
            problem = problem or "the run shares %d roots with the brief, and a none needs %d (the brief's roots: %s); run `bin/item-search --prior-work` with the brief's own words" % (
                len(roots & pool), need, ", ".join(sorted(brief_roots)) or "none")
            continue
        if run.capped:
            problem = problem or ("the run showed only part of its hits (`showing K of N`), and the hits not shown may hold the work: "
                                  "run `bin/item-search --prior-work` with more words until it shows every hit")
            continue
        named = " ".join(guard_merge.split_prior_work_qualifiers(claim.line)[1])  # an id counts inside a parenthesis, not in the words
        unnamed = [run.closest] if run.closest and not _names_id(named, run.closest) else []
        if run.first_hit == FIRST_HIT_UNSEEN:
            problem = problem or ("the run's output does not show its first hit (a pipe or a redirect cut the hit lines or the top of the output, or "
                                  "its first line is of no hit shape), and the none must name that hit: run `bin/item-search --prior-work` "
                                  "with no pipe and no redirect")
            continue
        if run.first_hit and not _names_id(named, run.first_hit):
            unnamed.append(run.first_hit)
        if unnamed:
            problem = problem or _unnamed_gap(run, unnamed)
            continue
        return None
    return _naming_cut(problem, found)


def _unnamed_gap(run, unnamed):
    """The refusal sentence for a none that leaves out an id its run printed: `unnamed` is the id of each one left out, the closest
    step and the first printed hit. The sentence shows the line to write: both ids the run printed, in the one parenthesis, then why."""
    ids = [("closest", run.closest)] if run.closest else []
    ids += [("hit", run.first_hit)] if run.first_hit else []
    return "the run printed %s, and the none must name %s: write `none found for <words> (%s, unrelated because ...)`" % (
        " and ".join("a closest step" if label == "closest" else "a hit" for label, _ in ids), " and ".join(unnamed),
        ", ".join("%s: %s" % pair for pair in ids))


def _names_id(text, ident):
    """True when `text` holds `ident` as a whole token: no letter, digit, `-`, `_` or `/` touches either end of it, and no `.` that a
    word character follows (`beta-step.json`) or precedes. A `.` that ends a sentence does not."""
    return re.search(r"(?<![\w/-])(?<!\w\.)" + re.escape(ident) + r"(?![\w/-])(?!\.\w)", text) is not None


def prior_none_backed(claim, found, brief=None):
    """True when prior_none_gap finds no gap."""
    return prior_none_gap(claim, found, brief) is None


def prior_gap_in_transcript(path, make_gap, session=""):
    """None when a --prior-work run in the session transcript at `path` backs, else the sentence `make_gap(runs)` gives for the
    runs read. The one reader of a transcript for every surface that asks for the run (the spawn guard, the question box): the
    runs are read newest first, the read ends at the first run that backs, and the agents' transcripts beside it are read only
    when the session's own leave it unbacked. A transcript that cannot be opened raises OSError: the caller reads that as unknown."""
    runs = []
    if prior_run_in_session(path, lambda found: make_gap(found) is None, session, runs):
        return None
    return make_gap(runs)


# The label words a question form puts at the start of its lines: they name no work, so they never count toward the roots a
# run must share with a question (a run of `goal problem` would otherwise back every box).
FORM_LABEL = re.compile(r"(?im)(?:^|(?<=\s))(?:goal|problem|based on|departs from|gain|lose)\b(?:[ \t]*\([^)\n]*\))?[ \t]*:")


def without_form_labels(text):
    """`text` with each question-form label (Goal:, Problem (stake):, Based on (kind):, Departs from:, Gain:, Lose:) removed."""
    return FORM_LABEL.sub(" ", text)


def suite_none_backed(claim, found):
    """True when each term of `claim` has an item-search of a test suite (a store that is a test path) that printed
    `0 hits` and was no wider than the term (_holds). A pull-request or branch search backs no none of a test case."""
    import guard_paths  # hooks/guard_paths.py: the one home of what a test path is
    return all(any(s.zero and s.stores and any(guard_paths.is_test_rel(label) for label in s.stores) and _holds(term, s, True)
                   for s in found) for term in claim.terms)


# ---- the word-weight scorer: the one home (hooks/question_form.py calls it for the past-ruling search, and the closest
# matches of a --prior-work run use it)

def word_weights(words, records, words_in):
    """A weight for each word of `words` (a set): 1 plus the log of how many times fewer records hold it than there are
    records. A word every record holds weighs 1; a word one record holds weighs most. A word no record holds weighs as
    one record's. `words_in(record)` gives the set of words a record holds; only those count."""
    total = max(len(records), 1)
    held = dict.fromkeys(words, 0)
    for record in records:
        for word in words_in(record) & words:
            held[word] += 1
    return {word: 1 + math.log(total / max(count, 1)) for word, count in held.items()}


def line_score(line, weights, words_in):
    """The summed weight of the words of `weights` that `words_in(line)` shares with it. Rounded, so equal sets score equal in
    any order of summing."""
    return round(sum(weights[word] for word in words_in(line) & weights.keys()), 6)


# ---- the item-search tool (bin/item-search): plain words over the stores that hold a repo's items

def _kind_path(name):
    """The layout's path of kind `name` (lint/layout.json), the one home of where a record lives."""
    return layout.kinds()[name]["path"].strip("/")


NOTES_STORE = _kind_path("notes")  # the folder of one-line notes; the past-rulings check (hooks/question_form.py) reads it by this name
TODO_STORE = _kind_path("todo")
DEFAULT_STORES = (_kind_path("decisions"), _kind_path("debts"), NOTES_STORE, TODO_STORE)
REPO_STORES_FILE = ".claude/item-stores.txt"  # one repo-relative path per line; replaces DEFAULT_STORES when it exists
USER_STORES_FILE = "item-stores.txt"  # in the config folder: one absolute path per line, added after the repo's stores
PRUNED_DIRS = (".git", "node_modules")  # folders a folder search does not enter
BINARY_PROBE = 8192  # bytes read from a file head to look for a NUL; a file with one is binary and is not searched
PRIOR_HITS_MAX = 100  # most hit lines a --prior-work run prints; its sources line comes first, so the cut never takes it  # time-pinned-ok: display only, cuts the printed hit lines; the total line still counts every hit
SHOWN_MAX = 40  # most hit lines printed; the last line still counts every hit  # time-pinned-ok: display only, the count line still counts every hit
HIT_TEXT_MAX = 200  # time-pinned-ok: display only, cuts the printed text of a hit, the count line is unchanged
Store = namedtuple("Store", "label path")  # label: what the stores line names; path: the file or folder to read
# The stores a --prior-work run adds to the repo's own: the concept pages, the glossary and the child list, each read when it exists.
PRIOR_STORES = ("docs/concepts", "GLOSSARY.md", "docs/children.txt")
PR_LIMIT = 1000  # GitHub search returns at most this many results (measured Dec 11, 2026: a search that 4657 matched returned 1000); a search that matches this many is capped, so the source is unknown  # time-pinned-ok: GitHub's own search cap, measured on that date; a run that hits it prints `unknown`, never a pass
INDEX_FILE = "prior-work-index.json.gz"  # the saved prior-work index, one per repo, in its git folder (never tracked, so never pushed)
INDEX_VERSION = 1
# hits: the lines to print; why: None, or what stopped the read; closest: [(id, text)] of the roadmap steps nearest the words (the
# roadmap source only; closest lines are no hits and change no count)
PriorSource = namedtuple("PriorSource", "label hits total why closest", defaults=((),))
CLOSEST_STEPS_MAX = 3  # time-pinned-ok: display only, cuts the printed closest lines; no count reads it
CLOSEST_RECORDS_MAX = 2  # time-pinned-ok: display only, cuts the printed closest lines; no count reads it


def _repo_of(start):
    """The folder that holds .git at or above `start` (a worktree's .git is a file), else `start`. No process starts."""
    here = os.path.abspath(start)
    while True:
        if os.path.exists(os.path.join(here, ".git")):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            return os.path.abspath(start)
        here = parent


def _config_dir():
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def _listed(path):
    """The non-blank, non-comment lines of a stores file, or [] when it cannot be read."""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return [line.strip() for line in handle if line.strip() and not line.lstrip().startswith("#")]
    except OSError:
        return []


def user_store_paths():
    """The lines of USER_STORES_FILE in the config folder (blank and `#` lines skipped), existing paths or not, or None
    when that file does not exist. A file that cannot be read or decoded raises OSError or ValueError, so a caller can tell
    it from an absent one. The one reader of this file: item_stores and the past-ruling check (hooks/question_form.py)
    both call it."""
    path = os.path.join(_config_dir(), USER_STORES_FILE)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as handle:
        return [line.strip() for line in handle if line.strip() and not line.lstrip().startswith("#")]


def item_stores(repo):
    """The Stores of `repo` that exist, in search order: the repo's own (the lines of REPO_STORES_FILE, else
    DEFAULT_STORES), then the user's (user_store_paths, which is how a store outside the repo, such as the ledger sheet,
    joins). A store that is missing is left out, so a stores line never names a place that was not read. The one reader of
    the stores list."""
    repo = os.path.abspath(repo)
    own = os.path.join(repo, *REPO_STORES_FILE.split("/"))
    listed = _listed(own) if os.path.isfile(own) else list(DEFAULT_STORES)
    stores = [Store(rel.replace("\\", "/").rstrip("/"), os.path.join(repo, *rel.replace("\\", "/").split("/")))
              for rel in listed]
    try:
        user = user_store_paths() or []
    except (OSError, ValueError):
        user = []
    stores += [Store(line.replace("\\", "/"), line) for line in user if os.path.isabs(line)]
    return [s for s in stores if os.path.exists(s.path)]


def _is_text(path):
    """True when the file at `path` is text: no NUL byte in its first BINARY_PROBE bytes. A file that cannot be opened counts
    as text, so the search reports it as unreadable instead of dropping it."""
    try:
        with open(path, "rb") as handle:
            return b"\0" not in handle.read(BINARY_PROBE)
    except OSError:
        return True


def _store_files(path, failed=None):
    """The text files of one store: the file itself, or each regular text file under the folder (any suffix; PRUNED_DIRS
    are not entered), in name order, whatever its size. A binary file (_is_text) is left out without a word. A folder that
    cannot be listed adds its path to the list `failed` (when given)."""
    if os.path.isfile(path):
        return [path] if _is_text(path) else []
    found = []
    note = (lambda error: failed.append(error.filename or path)) if failed is not None else None
    for folder, dirs, names in os.walk(path, onerror=note):
        dirs[:] = sorted(d for d in dirs if d not in PRUNED_DIRS)
        found += [full for full in (os.path.join(folder, n) for n in sorted(names)) if os.path.isfile(full) and _is_text(full)]
    return found


def _shown_path(path, repo):
    """`path` as a hit line prints it: relative to `repo` when it is under it, else absolute."""
    full = os.path.abspath(path)
    prefix = os.path.abspath(repo).rstrip("\\/") + os.sep
    return (os.path.relpath(full, repo) if full.startswith(prefix) else full).replace("\\", "/")


def _word_pattern(word):
    """The pattern of one search word. A root of ROOT_MIN letters or more matches any word that starts with it; a root that
    ends in e ("rule") also matches the forms that lost it ("ruling", "ruled"). A shorter word matches itself, with an s or
    es."""
    base = root(stem(word))
    if len(base) >= ROOT_MIN and base.endswith("e"):
        return re.compile(r"\b" + re.escape(base[:-1]) + r"(?:e|ing|ed)\w*", re.I)
    if len(base) >= ROOT_MIN:
        return re.compile(r"\b" + re.escape(base) + r"\w*", re.I)
    return re.compile(r"\b" + re.escape(base) + r"(?:s|es)?\b", re.I)


def search_stores(words, stores, repo, unreadable=None):
    """(hits, total) of a search: `hits` is up to SHOWN_MAX lines `path:line: text` of each line that holds a form of every
    word of `words`, case ignored, in the order of the stores; `total` counts every hit. A file or folder that cannot be
    read adds (its store, its path) to the list `unreadable` (when given): the caller drops that store from the stores
    line, since the search did not cover it. Each file is read line by line, so a file of any size is searched."""
    patterns = [_word_pattern(w) for w in words]
    shown, total = [], 0

    def shown_of(path):
        return _shown_path(path, repo)

    for store in stores:
        failed = []
        files = _store_files(store.path, failed)
        if unreadable is not None:
            unreadable += [(store, shown_of(path)) for path in failed]
        for path in files:
            shown_path = shown_of(path)
            try:
                with open(path, encoding="utf-8", errors="replace") as handle:
                    for number, line in enumerate(handle, 1):
                        if all(p.search(line) for p in patterns):
                            total += 1
                            if len(shown) < SHOWN_MAX:
                                shown.append("%s:%d: %s" % (shown_path, number, line.strip()[:HIT_TEXT_MAX]))
            except OSError:
                if unreadable is not None:
                    unreadable.append((store, shown_path))
    return shown, total


def _child(args, cwd, stdin=None):
    """The CompletedProcess of one child read in `cwd`, or the reason it could not run, as a string. A git read goes through
    the one runner of hooks/git_reads.py; gh starts through the same no-window start. Each read stops on a hang, at the hook's
    silence window, since a --prior-work run starts from a hook. `stdin` is text fed to a git read."""
    if HOOKS_DIR not in sys.path:
        sys.path.insert(0, HOOKS_DIR)
    import git_reads
    if args[0] == "git":
        why = []
        done = git_reads._git(cwd, *args[1:], stdin=stdin, why=why)
        if done is None:  # a hang and a failed start are two causes: the one text hid the 32,767-character start failure
            error = why[0] if why else None
            if isinstance(error, (subprocess.TimeoutExpired, git_reads.Hung)):
                return "git did not finish (%s)" % type(error).__name__
            return "git could not start (%s)" % (("%s: %s" % (type(error).__name__, " ".join(str(error).split())[:80])) if error else "unknown cause")
    else:
        resolve = getattr(git_reads._nowindow, "resolve_program", None)  # absent only when the no-window helper failed to land
        program = resolve(args[0]) if resolve else args[0]
        try:
            bound = {} if git_reads._nowindow is subprocess else {"hang": git_reads.silence_window()}
            done = git_reads._nowindow.run([program, *args[1:]], cwd=cwd, capture_output=True, encoding="utf-8", errors="replace",
                                           **bound, **git_reads._TREE)
        except FileNotFoundError:
            return "%s is not installed" % args[0]
        except Exception as error:  # a hang or a start failure: the source is unknown, not empty
            return "%s did not finish (%s)" % (args[0], type(error).__name__)
    if done.returncode:
        lines = [line for line in (done.stderr or "").strip().splitlines() if line.strip()]
        return "%s exited %d%s" % (args[0], done.returncode, ": " + lines[-1][:HIT_TEXT_MAX] if lines else "")
    return done


def _git_base(word):
    """The text of `word` that a git --grep reads as a substring: its root (the form the item-search matcher cuts to)."""
    base = root(stem(word))
    return base[:-1] if len(base) >= ROOT_MIN and base.endswith("e") else base


def _shown(lines):
    """(shown lines, total): up to PRIOR_HITS_MAX of `lines`, the most a --prior-work run prints; _print_prior cuts the whole."""
    return cut_list.render(lines, PRIOR_HITS_MAX)[:-1], len(lines)  # the home's cut, without its total line: _print_prior ends the list


def _prior_pull_requests(words, repo):
    """Every pull request, in every state, that GitHub's REST search finds for `words` in the repo of the origin: one gh
    call. REST, since a cloud session is refused GraphQL. `words` are query_words runs, so none reads as a qualifier."""
    def unknown(why):
        return PriorSource(SRC_PULL_REQUESTS, [], 0, why)

    slug = layout.repo_name(repo)  # the git config's origin, with no process
    if not slug:
        return unknown("no GitHub repo to search: the checkout has no origin remote, or one that is not GitHub")
    done = _child(["gh", "api", "-X", "GET", "search/issues", "-f", "q=repo:%s is:pr %s" % (slug, " ".join(words)),
                   "-f", "per_page=100", "--paginate"], repo)
    if isinstance(done, str):
        return unknown(done)
    text, at, pages, rows = done.stdout.strip(), 0, [], []
    try:
        while at < len(text):  # --paginate prints one JSON object a page, end to end
            page, at = json.JSONDecoder().raw_decode(text, re.compile(r"\s*").match(text, at).end())
            pages.append(page)
            rows += page["items"]
        total_count = max(page["total_count"] for page in pages)
        if total_count >= PR_LIMIT:
            return unknown("capped: %d match, and GitHub returns at most %d" % (total_count, PR_LIMIT))
        if any(page["incomplete_results"] for page in pages):
            return unknown("GitHub marked the results incomplete")
        if len(rows) < total_count:  # the pages stopped early
            return unknown("short: %d of %d matches were read" % (len(rows), total_count))
        lines = ["pull request #%s (%s): %s" % (row["number"],
                                                "merged" if row["pull_request"]["merged_at"] else row["state"], row["title"])
                 for row in rows]
    except (ValueError, KeyError, TypeError):
        return unknown("gh printed rows that could not be read")
    shown, total = _shown(lines)
    return PriorSource(SRC_PULL_REQUESTS, shown, total, None)


def _prior_branches(repo, patterns):
    """(PriorSource, the ref names listed, {ref name: commit it points at}): each branch ref, archive/* and the remote-tracking
    ones too, whose name holds every word. The one read of the refs: the saved index reads its tips from it."""
    done = _child(["git", "for-each-ref", "--format=%(objectname) %(refname)"], repo)
    if isinstance(done, str):
        return PriorSource(SRC_BRANCHES, [], 0, done), [], {}
    tips = {}  # every ref (tags, stash and the janitor's refs too), so the index covers every commit a ref reaches
    for line in done.stdout.splitlines():
        sha, _, ref = line.strip().partition(" ")
        if ref:
            tips[ref] = sha
    refs = [ref for ref in tips if ref.startswith(("refs/heads/", "refs/remotes/"))]
    names = [ref.split("/", 2)[2] for ref in refs]
    hits = ["branch %s" % name for name in names if all(p.search(name) for p in patterns)]
    shown, total = _shown(hits)
    return PriorSource(SRC_BRANCHES, shown, total, None), refs, tips


def _git_dir(repo, own=False):
    """The git folder that holds the repo's objects (a worktree's own folder points at it by `commondir`), else None. With
    `own`, a linked worktree's own git folder. No process."""
    dot = os.path.join(repo, ".git")
    try:
        if os.path.isfile(dot):
            with open(dot, encoding="utf-8") as handle:
                text = handle.read().strip()
            if not text.startswith("gitdir:"):
                return None
            own_dir = os.path.normpath(os.path.join(repo, text[len("gitdir:"):].strip()))
            common = os.path.join(own_dir, "commondir")
            if not own and os.path.isfile(common):
                with open(common, encoding="utf-8") as handle:
                    return os.path.normpath(os.path.join(own_dir, handle.read().strip()))
            return own_dir
    except OSError:
        return None
    return dot if os.path.isdir(dot) else None


def _load_index(repo):
    """The saved prior-work index of `repo` (a dict), or an empty one when there is none, it is of another version or it cannot
    be read: a later step then builds it whole."""
    folder = _git_dir(repo)
    if folder:
        try:
            with gzip.open(os.path.join(folder, INDEX_FILE), "rt", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict) and data.get("version") == INDEX_VERSION:
                return data
        except (OSError, ValueError, EOFError, zlib.error):  # a damaged index is rebuilt, never a crash
            pass
    return {"version": INDEX_VERSION}


def _save_index(repo, index):
    """Write the index whole, by a temporary file and a rename. A git folder that cannot be written leaves the run
    working without the index. It holds commit messages and roadmap file lines only: text the repo already commits."""
    folder = _git_dir(repo)
    if not folder:
        return
    temp = os.path.join(folder, INDEX_FILE + ".%d.tmp" % os.getpid())
    try:
        with gzip.open(temp, "wt", encoding="utf-8", compresslevel=6) as handle:
            json.dump(index, handle)
        os.replace(temp, os.path.join(folder, INDEX_FILE))
    except OSError:
        try:
            os.remove(temp)
        except OSError:
            pass


def _rev_input(heads, excluded=()):
    """The `--stdin` input of one revision read, from the one home in hooks/git_reads.py."""
    if HOOKS_DIR not in sys.path:
        sys.path.insert(0, HOOKS_DIR)
    import git_reads
    return git_reads.rev_input(heads, excluded)


def _read_commits(repo, heads, excluded):
    """([short hash, message] of each commit the commits `heads` reach, minus those `excluded` reaches), or the reason it could
    not run. The tips are named, not `--all`, so the index and its count stand on the same set. The tips go to git on its
    input, never as arguments: a clone with thousands of refs passes the 32,767-character Windows command line (decision
    shared-savings-every-surface)."""
    done = _child(["git", "log", "--format=%x1e%h%x1f%B", "--stdin"], repo, stdin=_rev_input(heads, excluded))
    if isinstance(done, str):
        return done
    rows = []
    for record in done.stdout.split("\x1e"):
        short, _, message = record.partition("\x1f")
        if short.strip():
            rows.append([short.strip(), message.strip()])
    return rows


def _indexed_commits(repo, index, tips):
    """(commit rows, why): every commit on every ref, from the index plus the commits since it. Refs unchanged since the index:
    no commit read at all. Else one `git log` of what the old tips do not reach, and one count to prove nothing left the
    history (a rewritten ref); a count that differs, or an old tip git no longer holds, rebuilds the index whole."""
    old = index.get("tips") or {}
    rows = index.get("commits")
    heads = sorted(set(tips.values()))
    if isinstance(rows, list) and old and set(old.values()) == set(tips.values()):
        return rows, None
    if isinstance(rows, list) and old:
        added = _read_commits(repo, heads, sorted(set(old.values())))
        count = _child(["git", "rev-list", "--count", "--stdin"], repo, stdin=_rev_input(heads))
        if isinstance(added, list) and not isinstance(count, str) and count.stdout.strip() == str(len(rows) + len(added)):
            rows = rows + added
            index["commits"], index["tips"] = rows, dict(tips)
            return rows, None
    rows = _read_commits(repo, heads, ())
    if isinstance(rows, str):
        return None, rows
    index["commits"], index["tips"] = rows, dict(tips)
    return rows, None


def _prior_commits(repo, patterns, index, tips):
    """The commit messages, on every ref, that hold a form of every word, read from the saved index and its changed part."""
    rows, why = _indexed_commits(repo, index, tips)
    if why:
        return PriorSource(SRC_COMMITS, [], 0, why)
    lines = ["commit %s: %s" % (short, (message.splitlines() or [""])[0][:HIT_TEXT_MAX])
             for short, message in rows if all(p.search(message) for p in patterns)]
    shown, total = _shown(lines)
    return PriorSource(SRC_COMMITS, shown, total, None)


def _roadmap_lines(ref, sha, repo, index):
    """([path, line number, text] of every line of the roadmap steps and the ruled store, as the checkout holds the record
    branch `ref`, or the reason it could not be read). The index keeps them keyed by the commit `ref` points at, so a ref that
    has not moved costs no read."""
    saved = index.get("roadmap")
    if isinstance(saved, dict) and saved.get("ref") == ref and saved.get("sha") == sha and isinstance(saved.get("lines"), list):
        return saved["lines"], None
    rows, why = ruled_store.record_lines(sha, lambda args: _child(args, repo))
    if why:
        return None, why
    index["roadmap"] = {"ref": ref, "sha": sha, "lines": rows}
    return rows, None


def _prior_roadmap(ref, sha, repo, patterns, index):
    """The lines of the roadmap steps and the ruled store's files, as the checkout holds the record branch `ref`, that hold a
    form of every word. A ruling that no step repeats is found only by reading its folder."""
    rows, why = _roadmap_lines(ref, sha, repo, index)
    if why:
        return PriorSource(SRC_ROADMAP, [], 0, why)
    lines = ["%s:%s: %s" % (path, number, text[:HIT_TEXT_MAX]) for path, number, text in rows if all(p.search(text) for p in patterns)]
    shown, total = _shown(lines)
    return PriorSource(SRC_ROADMAP, shown, total, None, _closest(_step_units(rows), patterns, CLOSEST_STEPS_MAX))


def _closest(units, patterns, limit):
    """[(id, text)] of up to `limit` of `units` nearest the words of `patterns`, best first. A unit is (id, [text line, ...]);
    it scores the summed weight of the words its lines hold together (word_weights: a rarer word weighs more). A unit that holds
    none is left out, and so is one with a line that holds every word: that line is a hit, and a closest line is no hit. Ties keep the order of `units`. The text is the unit's best-scoring line (the first of equals)."""
    keys = list(dict.fromkeys(p.pattern for p in patterns))
    by_key = {p.pattern: p for p in patterns}

    def in_text(text):
        return frozenset(k for k in keys if by_key[k].search(text))

    held = [(ident, lines, in_text("\n".join(lines))) for ident, lines in units]
    weights = word_weights(frozenset(keys), [h[2] for h in held], lambda words: words)
    every = frozenset(keys)
    scored = [(line_score(words, weights, lambda w: w), ident, lines) for ident, lines, words in held
              if words and not (words == every and any(in_text(line) == every for line in lines))]  # a line with every word is a hit
    scored.sort(key=lambda row: -row[0])  # stable: equal scores keep the order the units came in
    closest = []
    for _, ident, lines in scored[:limit]:
        best = max(lines, key=lambda line: line_score(in_text(line), weights, lambda w: w))  # max keeps the first of equals
        closest.append((ident, best.strip()[:HIT_TEXT_MAX]))
    return closest


def _step_units(rows):
    """[(step id, [text line, ...])] of the roadmap step files among `rows` ([path, line number, text] of _roadmap_lines), in the
    order the rows came in. A row of the ruled store is no step."""
    units = {}
    for path, _, text in rows:
        ident = ruled_store.step_slug(path)
        if ident is not None:
            units.setdefault(ident, []).append(text)
    return list(units.items())


def _record_units(stores, repo):
    """[(label, [text line, ...])] of the records of `stores`, read live: each text file of a folder store is a record named by
    its path, and each non-blank line of a file store is one named `<path> (line N)`. A file that cannot be read is left out."""
    units = []
    for store in stores:
        single = os.path.isfile(store.path)
        for path in _store_files(store.path):
            try:
                with open(path, encoding="utf-8", errors="replace") as handle:
                    lines = handle.read().splitlines()
            except OSError:
                continue
            shown = _shown_path(path, repo)
            if single:
                units += [("%s (line %d)" % (shown, number), [line]) for number, line in enumerate(lines, 1) if line.strip()]
            else:
                units.append((shown, lines))
    return units


def closest_records(words, stores, repo):
    """[(label, text)] of up to CLOSEST_RECORDS_MAX records of `stores` nearest `words` (_closest, _record_units)."""
    return _closest(_record_units(stores, repo), [_word_pattern(w) for w in words], CLOSEST_RECORDS_MAX)


def prior_sources(words, repo):
    """The PriorSource of each source of prior work outside the stores, in print order: the pull requests in every state
    (gh), the branches and the commit messages (git), the roadmap ref: the record branch the repo's layout names, searched
    when the checkout holds it, and printed `unknown` when that name cannot be read. The commit messages and the
    roadmap lines come from the saved index (_load_index) and the part that changed since. Cost: a run whose refs have not
    moved starts two processes (gh, git for-each-ref) and writes only the hang stop's temp files; a run with new commits adds a `git log` and a
    `git rev-list --count`, a moved roadmap ref adds a `git grep`, and either writes the index once; a first run starts
    every read and writes it. No network git verb."""
    patterns = [_word_pattern(w) for w in words]
    index = _load_index(repo)
    before = json.dumps(index, sort_keys=True)
    branches, refs, tips = _prior_branches(repo, patterns)
    found = [_prior_pull_requests(words, repo), branches]
    if refs:
        found.append(_prior_commits(repo, patterns, index, tips))
    else:
        found.append(PriorSource(SRC_COMMITS, [], 0, branches.why or "no ref to read"))
    pair, why = ruled_store.record_refs(repo)  # the pair is empty when there is a reason
    ref = next((r for r in pair if r in refs), None)
    if why:
        found.append(PriorSource(SRC_ROADMAP, [], 0, why))
    elif ref:
        found.append(_prior_roadmap(ref, tips[ref], repo, patterns, index))
    if len(index) > 1 and json.dumps(index, sort_keys=True) != before:
        _save_index(repo, index)  # written only when this run changed it
    return found


def _split_in(argv):
    """(paths, rest): the values of each `--in <path>` (or `--in=<path>`) of `argv`, and the other arguments. A trailing
    `--in` with no value is dropped."""
    paths, rest, take = [], [], False
    for arg in argv:
        if take:
            paths.append(arg)
            take = False
        elif arg == IN_FLAG:
            take = True
        elif arg.startswith(IN_FLAG + "="):
            paths.append(arg[len(IN_FLAG) + 1:])
        else:
            rest.append(arg)
    return paths, rest


def main(argv):
    """bin/item-search [--prior-work] [--in <path>]... <words...>: print each hit, then always the last line `N hits in
    <stores> for <words>`. With --prior-work the run also reads every other source of prior work (prior_sources, and the
    concept pages, the glossary and the child list as stores), prints `sources searched: N/N` first, then `unknown: <source> (<why>)` for each source that could
    not run, before the last line; its N counts the hits of every source that ran, and its stores
    line names each of them (decision shared-savings-every-surface, Read A).
    Each `--in` path (a file or a folder) is searched after the stores and named in the stores line, so a
    session with no stores file can name the file it needs. A path that does not exist prints `absent: <path>`, and a store
    with a file that cannot be read prints `unreadable: <path>`; both are left out of the stores line: it was not read, so no
    count covers it. So is a path that holds no text file to read: a file with a NUL byte near its start is binary and is
    skipped quietly, and a folder walk does not enter PRUNED_DIRS. A text file of any size is searched line by line.
    Exit 0 on hits and on none, so the exit code never tells one from the other; 2 for a call with no word or with no store at all."""
    utf8_streams.force_utf8_streams(errors="replace")
    prior = PRIOR_FLAG in argv
    extra, rest = _split_in([a for a in argv if a != PRIOR_FLAG])
    words = query_words(rest)
    if not words:
        print("usage: item-search [--prior-work] [--in <path>]... <words...>", file=sys.stderr)
        return 2
    repo = _repo_of(os.getcwd())
    stores = item_stores(repo)
    if prior:
        listed = {os.path.normcase(os.path.abspath(s.path)) for s in stores}
        stores += [Store(rel, os.path.join(repo, rel)) for rel in PRIOR_STORES
                   if os.path.exists(os.path.join(repo, rel)) and os.path.normcase(os.path.abspath(os.path.join(repo, rel))) not in listed]
    for given in extra:
        path = os.path.abspath(os.path.expanduser(given))
        if not os.path.exists(path):
            print("absent: %s" % given.replace("\\", "/"))
        elif not any(os.path.normcase(os.path.abspath(s.path)) == os.path.normcase(path) for s in stores):
            unlisted = []
            if _store_files(path, unlisted) or unlisted:  # no file read and none failed: leave it out of the stores line
                stores.append(Store(given.replace("\\", "/"), path))
    if not stores:
        print("item-search: no store of %s exists (looked for %s and the stores files)" % (repo, ", ".join(DEFAULT_STORES)),
              file=sys.stderr)
        return 2
    failed = []
    shown, total = search_stores(words, stores, repo, failed)
    dropped = {store.path for store, _ in failed}  # a store with a file not read is not covered by a count
    covered = [s for s in stores if s.path not in dropped]
    if prior:
        return _print_prior(words, repo, stores, covered, failed, shown, total)
    for line in shown:
        print(line)
    for _, path in failed:
        print("unreadable: %s" % path)
    if total > len(shown):
        print("(%d more hits not shown)" % (total - len(shown)))
    if not covered:
        print("item-search: no store could be read, so no count covers any", file=sys.stderr)
        return 2
    print("%d hits in %s for %s" % (total, ", ".join(s.label for s in covered), " ".join(words)))
    return 0


def _print_prior(words, repo, stores, covered, failed, shown, total):
    """Print a --prior-work run: `sources searched: N/N` first, then each `unreadable:` and `unknown:` line, then up to
    PRIOR_HITS_MAX hit lines and a total line (`showing K of N`, or `total: N`), then up to CLOSEST_STEPS_MAX `closest step:` and
    CLOSEST_RECORDS_MAX `closest record:` lines (no hit, no count), then the sources line again, then the last line, which ends
    ` (closest: <id>)` when a closest step printed. The sources line comes first
    and again just before the last line, so a reader that cuts a long output from the top (`tail -N`) or the bottom keeps it."""
    others = prior_sources(words, repo)
    gaps = [(s.label, "a file of it could not be read") for s in stores if s.path in {st.path for st, _ in failed}]
    gaps += [(o.label, o.why) for o in others if o.why]
    hits = list(shown)
    for other in others:
        hits += other.hits
        total += other.total
    count = len(stores) + len(others)
    sources_line = "sources searched: %d/%d" % (count - len(gaps), count)
    print(sources_line)
    for _, path in failed:
        print("unreadable: %s" % path)
    for label, why in gaps:
        print("unknown: %s (%s)" % (label, why))
    kept = cut_list.render(hits, PRIOR_HITS_MAX)[:-1]
    print(*kept, cut_list.total_line(len(kept), total), sep="\n")
    steps = [step for other in others for step in other.closest]
    for ident, text in steps:
        print("closest step: %s: %s" % (ident, text))
    for label, text in closest_records(words, covered, repo):
        print("closest record: %s: %s" % (label, text))
    labels = [s.label for s in covered] + [o.label for o in others if not o.why]
    print(sources_line)  # plain: an installed guard reads this line with the pattern it was installed with
    print("%d hits in %s for %s%s" % (total, ", ".join(labels), " ".join(words), " (closest: %s)" % steps[0][0] if steps else ""))
    return 0
