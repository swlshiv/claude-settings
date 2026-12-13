#!/usr/bin/env python3
"""Fails if an agent or skill file sets a Haiku model in its frontmatter.

The guard's agent-model-floor rule reads the model a spawn names. An agent file's own
`model:` key names no model in the tool input, so the guard never sees it. This check reads
the files instead. Sonnet is the floor, except for the agent files named in
the guard's HAIKU_ROLES.

    python3 lint/check_agent_models.py [file ...]

With no argument it checks agents/*.md and skills/*/SKILL.md. Exits 0 and prints nothing when
clean. With no argument it also compares the guard's role lists with the role table (role_list_drift).
Exits 1 and names each file that sets a Haiku model, each agent file whose `model:` pin names a different
family than its role's row in the role table (pin_row_problem), each agent body that states the agent's own
model in fixed text or gives a report header a model slot with no line that names the source (body_problems),
each agent file with no `model:` pin, or an empty one (pin_missing_problem: it would run on the session model; skill files
carry no pin and are exempt), each agent file whose `effort:` differs from the first word of its role's Effort cell, or has
none while the row names an effort level (pin_effort_problem; a row whose cell is no level, such as `model default`, is not compared), each agent file that can reach an MCP tool it may not (session_tools_problem: frontmatter
`disallowedTools` must name `mcp__*`, or `tools` must be an allow-list with no MCP name; the designer and the design-reviewer need only the
claude-code-remote server withheld), and the model record
docs/decisions/agent-model-cap.md when its `lane` row's effort cell does not start
with the guard's LANE_EFFORT.

With no argument it also reads the judge calls of the repository (decision agent-model-cap, "All should be in one spot only"):
a Python call to invoke_model names its row of the model table with a literal `row=` key and types no model or effort, a typed
`--model` or `--effort` argument (two words, or one `--flag=value` word), a mod's `$.model.complete` model and effort and a
settings.json env copy are each compared with the row that names them (an effort that the row does not set is red, as one that
differs), and a row whose file is gone is red. Exit 1 names each red as file:line. Exit 2 means a row, model or effort that is no
literal, a source file or settings.json that cannot be read, could not be read; a red wins over it.
"""
import ast
import glob
import importlib.util
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
THIS_REPO = ROOT  # ROOT is patched to a fixture folder in the tests; the named exceptions are read only in this repository
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import layout  # noqa: E402  the one home of where records live (lint/layout.json)
sys.path.insert(0, os.path.join(ROOT, "hooks"))
from tool_lists_test import tokens, unread_list  # noqa: E402  the one reader of tool lists (hooks/tool_lists_test.py)
from shared_names import MODEL_FAMILIES  # noqa: E402  the one home of the model list (hooks/shared_names.py)
# One home for the role list: the guard's HAIKU_ROLES. Read it, never copy it.
_spec = importlib.util.spec_from_file_location("guard", os.path.join(ROOT, "hooks", "guard.py"))
_guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_guard)
import guard_agent_spawn as _spawn  # noqa: E402  the one reader of the judge rows, beside the role rows (hooks/guard_agent_spawn.py)
HAIKU_ROLES = tuple(role.lower() for role in _guard.HAIKU_ROLES)
LANE_EFFORT = _guard.LANE_EFFORT
REMOTE_SERVER = _guard.REMOTE_SERVER
# Every MCP tool, as an agent file's `disallowedTools` writes it. The designer, the design-reviewer and the two catch-all
# agents (general-purpose, claude) keep the built-in
# browser pane (agents/designer.md), so they withhold the outward servers (the remote server and the others their files
# list) and not `mcp__*`. The guard still refuses an agent's simulator call (rule agent-no-mcp-tools).
MCP_GLOB = "mcp__*"
MCP_KEEPING_ROLES = ("designer", "design-reviewer", "general-purpose", "claude")
LANE_RECORD = os.path.join(*layout.path(ROOT, "decisions").split("/"), "agent-model-cap.md")
LANE_ROW = re.compile(r"^\|\s*lane\b[^|]*\|[^|]*\|\s*([^|]*?)\s*\|\s*$", re.M)
MODEL_KEY = re.compile(r"^model\s*:\s*(.*)$", re.IGNORECASE)
# The self-model rules. An agent runs the model its spawn names, so its body must not state a model as its own. A
# sentence is a run of text up to `.`, `!` or `?` before a space, wrapped lines included. A chunk of sentences ends at
# a blank line or at a list, heading or table line, so one list item never joins the next.
MODEL_NAME = re.compile(r"\b(?:%s)\b" % "|".join(MODEL_FAMILIES), re.IGNORECASE)
OWN_MODEL = re.compile(r"\byour\b(?:(?!\byour\b).)*?\bmodel\b", re.IGNORECASE | re.DOTALL)
HEADER_WORD = re.compile(r"\b(?:PASS|FAIL|PARTIAL)\b")
MODEL_SLOT = re.compile(r"<model>|\bthe model\b", re.IGNORECASE)
# A backtick that opens straight onto the header word, with no backtick inside: a stray backtick earlier in the text
# opens no span here, as a pairing of backticks in order would have it.
HEADER_SPAN = re.compile(r"`(?:PASS|FAIL|PARTIAL)\b[^`]*`")
SOURCE_PHRASE = re.compile(r"powered by the model named", re.IGNORECASE)
CHUNK_START = re.compile(r"\s*(?:[-*+]\s|\d+[.)]\s|#|\|)")
SENTENCE = re.compile(r"\S.*?(?:[.!?](?=\s|\Z)|\Z)", re.DOTALL)


def frontmatter(text: str):
    """Return the frontmatter lines, [] with no frontmatter, None when it never closes."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    for end in range(1, len(lines)):
        if lines[end].strip() == "---":
            return lines[1:end]
    return None


def haiku_model(text: str) -> str:
    for line in frontmatter(text) or []:
        found = MODEL_KEY.match(line)
        if found and "haiku" in found.group(1).lower():
            return found.group(1).strip()
    return ""


def scalar(raw: str) -> str:
    """A frontmatter value without its quotes or a trailing ` # comment`; "" for a comment-only or null value."""
    return _guard.frontmatter_scalar(raw)


def pin_row_problem(text: str, table) -> str:
    """Why the file's `model:` pin differs from its role's row, or "" when it matches, has no pin, or its role has
    no row. The role is the frontmatter `name`, matched as the guard matches a spawn's role (role_name)."""
    keys = _guard.frontmatter_keys(frontmatter(text) or [])
    pin, name = scalar(keys.get("model", "")), scalar(keys.get("name", ""))
    row = table.get(_guard.role_name(table, name)) if table and name else None
    if not pin or row is None:
        return ""
    rank = _guard.role_model_rank(pin)
    if rank is not None and _guard.ROLE_MODEL_RANK[rank] == row:
        return ""
    return "model pin %r does not equal the role table's row %r for role %r (the pin must name the row's model)" % (
        pin, row, name)


def pin_effort_problem(text: str, effort_table) -> str:
    """Why the file's `effort:` differs from its role's row, or "" when it matches, the role has no row, or the row
    names no effort level (`model default`, `n/a`). The role is matched as in pin_row_problem. A file with no usable
    `effort:` value fails against a row that names a level."""
    keys = _guard.frontmatter_keys(frontmatter(text) or [])
    effort, name = scalar(keys.get("effort", "")), scalar(keys.get("name", ""))
    role = _guard.role_name(effort_table, name) if effort_table and name else None
    row = effort_table.get(role) if role else None
    if row not in _guard.EFFORT_LEVELS:
        return ""
    if not effort:
        return "frontmatter has no `effort:` value, or an empty one (every agent file with a row carries its row's effort)"
    if effort == row:
        return ""
    return "effort %r does not equal the role table's effort %r for role %r (the file must name the row's effort)" % (
        effort, row, name)


def pin_missing_problem(text: str) -> str:
    """Why the agent file has no usable `model:` pin, or "" when it has one. Every agent file pins its role's model."""
    keys = _guard.frontmatter_keys(frontmatter(text) or [])
    if scalar(keys.get("model", "")):
        return ""
    return "frontmatter has no `model:` pin, or an empty one (every agent file pins its role's model)"


def session_tools_problem(text: str) -> str:
    """Why the agent can reach an MCP tool it may not, or "" when it cannot. Every role but the four in MCP_KEEPING_ROLES
    withholds every MCP tool (rule agent-no-mcp-tools): `disallowedTools` holds MCP_GLOB, or `tools` is an allow-list with
    no MCP name. The four keep the browser pane and the simulator, so this check requires the claude-code-remote server withheld:
    `disallowedTools` names the whole server (`<server>__*` or the bare name), or `tools` is an allow-list with no entry
    for it. MCP_GLOB covers the server too. A deny of one remote tool leaves the rest reachable, so it does not count."""
    keys = _guard.frontmatter_keys(frontmatter(text) or [])
    field = unread_list(keys)
    if field:
        return "the %s list sits below its key, which this check does not read. Write it on the key's line" % field
    denied = tokens(scalar(keys.get("disallowedTools", "")))
    if MCP_GLOB in denied:
        return ""
    keeps = scalar(keys.get("name", "")).lower() in MCP_KEEPING_ROLES
    if keeps and (REMOTE_SERVER in denied or REMOTE_SERVER + "__*" in denied):
        return ""
    if "tools" in keys:
        allowed = tokens(scalar(keys["tools"]))
        if keeps and any(item == REMOTE_SERVER or item.startswith(REMOTE_SERVER + "__") for item in allowed):
            return "the tools allow-list names the %s server. No agent role needs it" % REMOTE_SERVER
        if not keeps and any(item.startswith("mcp__") for item in allowed):
            return "the tools allow-list names an MCP tool. An agent cannot answer a permission prompt, so it holds none"
        return ""
    if keeps:
        return "frontmatter `disallowedTools` must name %s__* (or the agent needs a `tools` allow-list with no entry for it)" % REMOTE_SERVER
    return "frontmatter `disallowedTools` must name %s, so the agent reaches no MCP tool (or it needs a `tools` allow-list with no MCP name)" % MCP_GLOB


def body_chunks(text: str):
    """The agent file's body as (first line number, text) chunks. The body starts after the closed frontmatter."""
    lines = text.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        start = next((n + 1 for n in range(1, len(lines)) if lines[n].strip() == "---"), 0)
    chunks, current = [], None
    for number in range(start, len(lines)):
        line = lines[number]
        if not line.strip():
            current = None
        elif current is None or CHUNK_START.match(line):
            current = [number + 1, [line]]
            chunks.append(current)
        else:
            current[1].append(line)
    return [(first, "\n".join(rows)) for first, rows in chunks]


def body_problems(text: str) -> list:
    """The (line, problem) pairs of an agent body that states the agent's own model in fixed text, or that has a report
    header with a model slot and no line that names where the model comes from (`powered by the model named`)."""
    found, slot_line = [], None
    sentences = [(first + chunk.count("\n", 0, hit.start()), hit.group())
                 for first, chunk in body_chunks(text) for hit in SENTENCE.finditer(chunk)]
    body = "\n".join(sentence for _, sentence in sentences)
    for line, sentence in sentences:
        own = OWN_MODEL.search(sentence)
        if own and MODEL_NAME.search(sentence):
            found.append((line + sentence.count("\n", 0, own.start()), "the body states the agent's own model "
                          "in fixed text. Name the model from the system prompt line, never from this file."))
        for span in HEADER_SPAN.finditer(sentence):
            if MODEL_NAME.search(span.group()):
                found.append((line + sentence.count("\n", 0, span.start()), "the report header %s names a model. "
                              "Use a <model> slot." % span.group()))
        word = HEADER_WORD.search(sentence)
        if slot_line is None and word and MODEL_SLOT.search(sentence):
            slot_line = line + sentence.count("\n", 0, word.start())
    if slot_line is not None and not SOURCE_PHRASE.search(" ".join(body.split())):
        found.append((slot_line, "the report header has a model slot, and no body line names the source with "
                      "`powered by the model named`."))
    return sorted(found)


def is_haiku_role(path: str) -> bool:
    return (os.path.basename(os.path.dirname(path)) == "agents"
            and os.path.splitext(os.path.basename(path))[0].lower() in HAIKU_ROLES)


def is_lane_record(path: str) -> bool:
    return os.path.abspath(path).endswith(os.sep + LANE_RECORD)


def lane_effort_problem(text: str) -> str:
    """Why the lane row's effort cell is not the lane effort, or "" when it is."""
    rows = LANE_ROW.findall(text)
    if len(rows) != 1:
        return "needs one `lane` row with a model and an effort cell, found %d" % len(rows)
    if not rows[0].startswith(LANE_EFFORT):
        return "the `lane` row's effort cell must start with %r (the guard's LANE_EFFORT), found %r" % (
            LANE_EFFORT, rows[0])
    return ""


def role_list_problems() -> list:
    """The guard's role_list_drift lines for this repository, or one unknown line when the table or the agents
    folder cannot be read (verification-report-unknown-reads: unread is neither clear nor broken)."""
    try:
        list(_guard.role_agent_keys(ROOT))
        unread = _guard.role_model_table(ROOT) is None
    except OSError:
        unread = True
    if unread:
        return ["role lists: the role table or the agents folder could not be read, so drift is unknown."]
    return list(_guard.role_list_drift(ROOT))


def round_row_problems() -> list:
    """One line per round row of the model record whose model the guard cannot rank (the guard's role_round_drift) and per malformed review
    row (review_policy_drift), each named by the record's path, and one line when the record holds its role table and no round row (a missing table, or a header with no row): the guard then reads
    no round row and runs on its fallback. [] when the record cannot be read: role_list_problems reports that as unknown."""
    record = os.path.join(ROOT, LANE_RECORD)
    lines = ["%s: %s." % (record, line) for line in _guard.role_round_drift(ROOT) + _guard.review_policy_drift(ROOT)]
    if _guard.role_model_table(ROOT) is not None and _guard.role_round_table(ROOT) is None:
        lines.append("%s: the record holds no round row, so the guard runs on its built-in fallback." % record)
    return lines


# THE JUDGE CALLS (decision agent-model-cap). One table holds each judge's model and effort, and no call types them.
# Red is exit 1 with file:line. A row or model that is no literal cannot be read: exit 2, and a red wins over it.
SCAN_SKIP_DIRS = ("node_modules", "__pycache__", "testing")  # a dot folder (.git, .claude) is skipped too
TEST_FILE = re.compile(r"(?:^|/)(?:test_[^/]*|_test[^/]*|[^/]*_test\.py|[^/]*\.test\.[a-z]+)$")
MOD_FOLDER = "mods"  # a mod's source is read here; a mod cannot read the table
JS_SUFFIXES = (".mjs", ".js", ".cjs")
JS_REGEX_AFTER_CHARS = "(,=:[!&|?{;+-*<>%^~"  # a `/` after one of these opens a regex; after a name, a number, `)`, `]` or `}` it divides
# copy-of: lint/find_time_pinned.py: the home lists the words a call cannot follow; this is the subset after which `/` opens a regex, a different question that a pointer cannot answer
JS_REGEX_AFTER = ("return", "typeof", "case", "in", "of", "delete", "void", "throw", "new", "else", "do")
MOD_CALL = re.compile(r"\$\s*\??\.\s*model\s*\??\.\s*complete\s*(?:\?\.\s*)?\(")  # also the optional-chain forms `$.model?.complete(`
MOD_KEY = {"model": re.compile(r"model\s*:"), "effort": re.compile(r"effort\s*:")}
PATH_TOKEN = re.compile(r"`([^`\s]+)`")
JUDGE_CALL_WORDS = ("invoke_model", "model.complete", "set in the call")  # a row's model cell says it is a call's model
FILE_SUFFIX = re.compile(r"\.(?:py|mjs|js|cjs|sh|md|json)$")
MODEL_ARGV_FLAG = "--model"
EFFORT_ARGV_FLAG = "--effort"
UNTYPED = object()  # a mod call that has no such key: nothing typed, nothing to compare
FALLBACK_NAME = "JUDGE_FALLBACK_MODEL"  # the reader's one fallback (hooks/guard_agent_spawn.py); a call that uses it is a copy
assert hasattr(_spawn, FALLBACK_NAME), "hooks/guard_agent_spawn.py no longer holds %s" % FALLBACK_NAME


def rel_path(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def source_files():
    """([(relative path, text)], [relative path of each file that could not be read]) of the files the call scan reads: every .py file but a test file, and the extensionless scripts of bin/
    that start with a python shebang; the mods' .mjs, .js and .cjs files but a test file. A dot folder, node_modules, testing/ and a
    symlink loop are skipped. A symlinked folder is followed. A wanted file that cannot be read is listed, never passed over; an
    extensionless bin/ file that cannot be read and starts with no python shebang is no script of ours and is passed over."""
    found, unread, seen = [], [], set()
    for folder, dirs, names in os.walk(ROOT, followlinks=True):
        real = os.path.realpath(folder)
        if real in seen:
            dirs[:] = []
            continue
        seen.add(real)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SCAN_SKIP_DIRS)
        for name in sorted(names):
            path = os.path.join(folder, name)
            rel = rel_path(path)
            if TEST_FILE.search(rel):
                continue
            top = rel.split("/")[0]
            wanted = name.endswith(".py") or (top == "bin" and rel.count("/") == 1 and "." not in name)
            wanted = wanted or (top == MOD_FOLDER and name.endswith(JS_SUFFIXES))
            if not wanted:
                continue
            try:
                with open(path, encoding="utf-8-sig") as handle:
                    text = handle.read()
            except (OSError, UnicodeDecodeError):
                if "." in name or python_shebang(path):
                    unread.append(rel)
                continue
            if "." not in name and not text.startswith("#!") or ("." not in name and "python" not in text.split("\n", 1)[0]):
                continue
            found.append((rel, text))
    return found, unread


def python_shebang(path):
    """Whether the first bytes of the file are a python shebang line; False when it cannot be read."""
    try:
        with open(path, "rb") as handle:
            first = handle.readline(200)
    except OSError:
        return False
    return first.startswith(b"#!") and b"python" in first


def postfix_step(text, i):
    """Whether the code just before text[i] ends in `++` or `--`, which ends an operand: a `/` after it divides."""
    k = i - 1
    while k >= 0 and text[k].isspace():
        k -= 1
    return k >= 1 and text[k] in "+-" and text[k - 1] == text[k]


def js_code_only(text):
    """`text` with each comment, string, template literal's text and regex literal blanked to spaces, the quotes, the newlines and every
    offset kept. The code of a template's `${}` stays as code, its `${` and `}` blanked. A comment opener inside a string, a lone quote
    inside a comment and a multi-line template literal hide nothing and open nothing (rule building-scanner-respects-strings)."""
    out, n = list(text), len(text)

    def blank(start, end):
        for k in range(start, min(end, n)):
            if out[k] != "\n":
                out[k] = " "

    def template(i):
        """The index just past the backtick that closes the template whose opening backtick is just before i."""
        while i < n:
            if text[i] == "\\":
                blank(i, i + 2)
                i += 2
            elif text[i] == "`":
                return i + 1
            elif text[i:i + 2] == "${":
                blank(i, i + 2)
                i = code(i + 2, True)
            else:
                blank(i, i + 1)
                i += 1
        return n

    def code(i, in_expr):
        """Scan code from i. With in_expr, stop just past the `}` that closes the `${` it was opened by."""
        last_char, word, last_word, depth = "", "", "", 0
        while i < n:
            c = text[i]
            if c.isalnum() or c in "_$":
                word += c
                i += 1
                continue
            if word:
                last_word, last_char, word = word, word[-1], ""
            if c == "/" and text[i + 1:i + 2] == "/":
                end = text.find("\n", i)
                end = n if end < 0 else end
                blank(i, end)
                i = end
                continue
            if c == "/" and text[i + 1:i + 2] == "*":
                end = text.find("*/", i + 2)
                end = n if end < 0 else end + 2
                blank(i, end)
                i = end
                continue
            if c in "'\"":
                j = i + 1
                while j < n and text[j] != c and text[j] != "\n":
                    j += 2 if text[j] == "\\" else 1
                blank(i + 1, j)
                i, last_char, last_word = min(j + 1, n), c, ""
                continue
            if c == "`":
                i, last_char, last_word = template(i + 1), c, ""
                continue
            if c == "/" and (last_char == "" or last_char in JS_REGEX_AFTER_CHARS and not postfix_step(text, i) or last_word in JS_REGEX_AFTER and last_char.isalnum()):
                j, in_class = i + 1, False
                while j < n and text[j] != "\n":
                    if text[j] == "\\":
                        j += 2
                        continue
                    if text[j] == "[":
                        in_class = True
                    elif text[j] == "]":
                        in_class = False
                    elif text[j] == "/" and not in_class:
                        break
                    j += 1
                blank(i, j + 1)
                i, last_char, last_word = min(j + 1, n), "/", ""
                continue
            if in_expr and c == "{":
                depth += 1
            elif in_expr and c == "}":
                if depth == 0:
                    blank(i, i + 1)
                    return i + 1
                depth -= 1
            if not c.isspace():
                last_char = c
            i += 1
        return n

    code(0, False)
    return "".join(out)


def js_call_end(masked, start):
    """The index just past the `)` that closes the `(` at masked[start], or None when it never closes."""
    depth = 0
    for k in range(start, len(masked)):
        if masked[k] in "([{":
            depth += 1
        elif masked[k] in ")]}":
            depth -= 1
            if depth == 0:
                return k + 1
    return None


def key_form(masked, text, k, key):
    """The end of the property key at masked[k] when it spells `key`, as ("colon" | "shorthand", end): a bare `key:` or a quoted
    `"key":` or a computed `["key"]:` key (colon), or a bare `key` that stands for a variable (shorthand). None when no such key starts
    here. Quotes in `masked` mark where a string starts, so a key inside a string or a comment is never read."""
    if masked[k] in "'\"`":
        found = re.compile(r"(['\"`])%s\1\s*:" % key).match(text, k)
    elif masked[k] == "[":
        found = re.compile(r"\[\s*(['\"`])%s\1\s*\]\s*:" % key).match(text, k)
    else:
        found = MOD_KEY[key].match(masked, k)
        if found is None and re.compile(r"%s\s*(?=[,}])" % key).match(masked, k):
            return "shorthand", k + len(key)
    return ("colon", found.end()) if found else None


def mod_key_literal(masked, text, open_at, end, key):
    """The string literal that the `key:` entry (`model` or `effort`) of the call whose `(` is at open_at holds; None when the entry is
    shorthand or holds anything but a quoted string; UNTYPED when the call has no such entry. An entry starts after `{` or `,`, so
    `key` inside another entry's value (`why: ok ? effort : "none"`) is no entry. `masked` is js_code_only(text)."""
    depth, k, prev = 0, open_at + 1, ""
    while k < end - 1:
        ch = masked[k]
        found = key_form(masked, text, k, key) if depth == 1 and prev in ("{", ",") and ch not in ")]}" and not ch.isspace() else None
        if found:
            form, stop = found
            if form == "shorthand":
                return None
            inner = 0
            while stop < end - 1:
                cur = masked[stop]
                if cur in "([{":
                    inner += 1
                elif cur in ")]}":
                    if inner == 0:
                        break
                    inner -= 1
                elif cur == "," and inner == 0:
                    break
                stop += 1
            literal = re.fullmatch(r"""\s*(['"])([^'"]*)\1\s*""", text[found[1]:stop])
            return literal.group(2) if literal else None
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if not ch.isspace():
            prev = ch
        k += 1
    return UNTYPED


def mod_calls(text):
    """[(line, model, effort)] for each `$.model.complete(` call of a mod source. model None: the call's `model` is no string literal, or
    it has none to read. effort UNTYPED: the call types none; None: its `effort` is no string literal."""
    masked, calls = js_code_only(text), []
    for hit in MOD_CALL.finditer(masked):
        end = js_call_end(masked, hit.end() - 1)
        model = mod_key_literal(masked, text, hit.end() - 1, end, "model") if end is not None else None
        effort = mod_key_literal(masked, text, hit.end() - 1, end, "effort") if end is not None else None
        calls.append((text.count("\n", 0, hit.start()) + 1, None if model is UNTYPED else model, effort))
    return calls


def effort_problem(typed, rows):
    """What the rows say that a typed effort differs from ("its row sets none", "its row says high"), or "" when it matches one. `rows` is
    [(model, effort)]; a row's effort None means the row sets none, so any typed effort is red."""
    efforts = sorted({effort for _model, effort in rows if effort})
    if str(typed).lower() in efforts:
        return ""
    if not efforts:
        return "its row sets none"
    return "its row says %s" % " or ".join(efforts)


def untyped_effort_problem(rows):
    """What the rows say that a call which passes no effort differs from ("its row says xhigh"), or "" when a row sets none. `rows` is
    [(model, effort)], the rows a call is held to."""
    if not rows or any(effort is None for _model, effort in rows):
        return ""
    return "its row says %s" % " or ".join(sorted({effort for _model, effort in rows}))


def effort_cell_problem(cell):
    """Why a judge row's Effort cell is neither an effort level nor a no-effort cell (`model default: ...`, `none set: ...`), or "". The guard
    reads a cell with no level as "no effort", so a typo (`xhgih`) would change the call in silence."""
    text = cell.replace("`", "")
    word = _spawn.ROLE_FIRST_WORD.match(text)
    if (word and word.group(1).lower() in _spawn.EFFORT_LEVELS) or _spawn.NO_EFFORT_CELL.match(text):
        return ""
    return "its effort cell %r starts with neither an effort level (%s) nor a no-effort cell (`model default`, `session default`, `none set`, `n/a`)" % (
        cell, ", ".join(_spawn.EFFORT_LEVELS))


def judge_call_rows():
    """({key: (model, effort)}, {file path: [(model, effort) of the rows that name it, lower case]}, [problems]) of the model record, or (None, {}, []) when
    it cannot be read (role_list_problems says so). A row names a file in a backticked path of its first cell. A row that is a call's row
    (its model cell says so) whose file is gone is a problem."""
    cells = _spawn.judge_row_cells(ROOT)
    if cells is None:
        return None, {}, []
    rows, by_file, problems = {}, {}, []
    record = os.path.join(ROOT, LANE_RECORD)
    for key, model, effort, row in cells:
        rows.setdefault(key, (model, effort))
        named_file = False
        for token in PATH_TOKEN.findall(row[0]):
            if "/" not in token and not FILE_SUFFIX.search(token):
                continue
            named_file = True
            by_file.setdefault(token, []).append((model.lower(), effort))
            if any(word in row[1] for word in JUDGE_CALL_WORDS) and not os.path.exists(os.path.join(ROOT, token)):
                problems.append("%s: judge row %r names %s, which does not exist." % (record, key, token))
        cell_problem = effort_cell_problem(row[2]) if named_file else ""
        if cell_problem:
            problems.append("%s: judge row %r: %s." % (record, key, cell_problem))
    return rows, by_file, problems


def constants_of(tree):
    """{name: string value, or None for a name that holds anything else} of a module's top-level assignments."""
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    found[target.id] = node.value.value if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str) else None
    return found


def callee_name(node):
    return node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else ""


def model_aliases(tree):
    """The names that stand for invoke_model in one source: `from x import invoke_model as home` and `home = x.invoke_model`."""
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            found.update(a.asname for a in node.names if a.name == "invoke_model" and a.asname)
        elif isinstance(node, ast.Assign) and callee_name(node.value) in found | {"invoke_model"}:
            found.update(t.id for t in node.targets if isinstance(t, ast.Name))
    return found


HANDOFF_CALLS = frozenset(("submit", "map", "starmap", "apply", "apply_async", "map_async", "run_in_executor", "to_thread", "partial", "Thread", "Process"))


class CallScan(ast.NodeVisitor):
    """The invoke_model calls, the invoke_model definitions and the `--model` argument lists of one Python source, as (line, kind, text)
    findings, kind "red" or "unknown"."""

    def __init__(self, rel, rows, by_file, modules, own, aliases=frozenset(), home=False):
        self.home = home  # the source defines invoke_model: its helpers hand on the model and effort their caller gave them
        self.rel, self.rows, self.by_file, self.modules, self.own = rel, rows, by_file, modules, own
        self.aliases = aliases | {"invoke_model"}
        self.found, self.params, self.scopes, self.touched = [], [], [], []

    def add(self, node, kind, text):
        self.found.append((node.lineno, kind, text))

    def resolve(self, node):
        """("literal", value), ("fallback", None) for the reader's fallback name, or ("unknown", None)."""
        if isinstance(node, ast.Constant):
            return ("literal", node.value) if isinstance(node.value, str) or node.value is None else ("unknown", None)
        name = node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else None
        if name == FALLBACK_NAME:
            return ("fallback", None)
        if isinstance(node, ast.Name):
            if any(node.id in frame for frame in self.params):
                return ("unknown", None)
            value = self.own.get(node.id)
            return ("literal", value) if isinstance(value, str) else ("unknown", None)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            value = self.modules.get(node.value.id, {}).get(node.attr)
            return ("literal", value) if isinstance(value, str) else ("unknown", None)
        return ("unknown", None)

    def visit_FunctionDef(self, node):
        names = {a.arg for a in node.args.args + node.args.kwonlyargs + node.args.posonlyargs}
        for extra in (node.args.vararg, node.args.kwarg):
            if extra:
                names.add(extra.arg)
        if node.name == "invoke_model":
            positional = node.args.posonlyargs + node.args.args
            defaults = [None] * (len(positional) - len(node.args.defaults)) + list(node.args.defaults)
            pairs = list(zip(positional, defaults)) + list(zip(node.args.kwonlyargs, node.args.kw_defaults))
            for arg, default in pairs:
                if arg.arg in ("model", "effort") and isinstance(default, ast.Constant) and isinstance(default.value, str):
                    self.add(node, "red", "def invoke_model types a default %s %r. The table holds it." % (arg.arg, default.value))
        positional = node.args.posonlyargs + node.args.args
        defaulted = {a.arg for a in positional[len(positional) - len(node.args.defaults):]}
        defaulted |= {a.arg for a, d in zip(node.args.kwonlyargs, node.args.kw_defaults) if d is not None}
        rebound = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del))}
        rebound |= {n.name for n in ast.walk(node) if isinstance(n, ast.ExceptHandler) and n.name}
        self.params.append(names)
        self.touched.append(defaulted | rebound)
        self.scopes.append(node)
        self.generic_visit(node)
        self.scopes.pop()
        self.touched.pop()
        self.params.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Call(self, node):
        """A call of invoke_model, or a hand-off of it (a pool's submit and the like, a thread's target): the carrying call's keywords
        are the model call's. A call that only takes the name (`callable(x)`, `functools.wraps(x)`) is no hand-off."""
        name = callee_name(node.func)
        if name in self.aliases:
            self.check_call(node, 0)
        elif name in HANDOFF_CALLS:
            for index, arg in enumerate(node.args):
                if callee_name(arg) in self.aliases:
                    self.check_call(node, index + 1)
                    break
            else:
                if any(kw.arg == "target" and callee_name(kw.value) in self.aliases for kw in node.keywords):
                    self.thread_call(node)
        self.generic_visit(node)

    def thread_call(self, node):
        """`Thread(target=x.invoke_model, args=(...), kwargs={...})`: the args tuple and the kwargs dict are the model call's. One that
        is no literal tuple or dict cannot be read."""
        given = {kw.arg: kw.value for kw in node.keywords if kw.arg}
        args, kwargs = given.get("args"), given.get("kwargs")
        args_read = args is None or isinstance(args, (ast.Tuple, ast.List)) and not any(isinstance(a, ast.Starred) for a in args.elts)
        kwargs_read = kwargs is None or isinstance(kwargs, ast.Dict) and all(isinstance(k, ast.Constant) and isinstance(k.value, str) for k in kwargs.keys)
        keys = [ast.keyword(arg=k.value, value=v) for k, v in zip(kwargs.keys, kwargs.values)] if kwargs is not None and kwargs_read else []
        self.check_call(node, 0, (list(args.elts) if args is not None and args_read else [], keys, not (args_read and kwargs_read)))

    def own_spread(self, node):
        """(opaque, forwards): whether the call spreads an *args or **kwargs that is not its own function's, and whether it spreads its
        function's own. A forward counts only inside invoke_model or an alias of it, which hands its caller's arguments on and has its
        callers judged; a wrapper of any other name that forwards stays unreadable."""
        own = self.scopes[-1].args if self.scopes else None
        mine = (own.vararg.arg if own and own.vararg else None, own.kwarg.arg if own and own.kwarg else None)
        spread = [(a.value, mine[0]) for a in node.args if isinstance(a, ast.Starred)]
        spread += [(kw.value, mine[1]) for kw in node.keywords if kw.arg is None]
        home = bool(self.scopes) and self.scopes[-1].name in self.aliases
        opaque = any(not (home and isinstance(value, ast.Name) and value.id == name) for value, name in spread)
        return opaque, bool(spread) and not opaque

    def check_call(self, node, skip, given=None):
        """`given` is (args, keywords, opaque) of the call that a carrying call hides, a thread's `args=` and `kwargs=`."""
        if given:
            args, carried, opaque = given
            keywords, forwards = {kw.arg: kw.value for kw in carried}, False
        else:
            args = node.args[skip:]
            keywords = {kw.arg: kw.value for kw in node.keywords if kw.arg}
            opaque, forwards = self.own_spread(node)
        red = []
        for field in ("model", "effort"):
            if field in keywords:
                kind, value = self.resolve(keywords[field])
                if kind == "unknown":
                    self.add(node, "unknown", "invoke_model call's %s is no literal, so it cannot be read" % field)
                else:
                    red.append("types its %s%s. The row holds it" % (field, " " + repr(value) if kind == "literal" else ""))
        for extra in args[1:]:
            kind, value = self.resolve(extra) if not isinstance(extra, ast.Starred) else ("unknown", None)
            if kind != "unknown":
                red.append("types an argument %r after the prompt. The row holds the model and effort" % (value,))
        if opaque:
            self.add(node, "unknown", "invoke_model call passes *args or **kwargs, so its row and model cannot be read")
        key = keywords.get("row")
        if key is None:
            if not (opaque or forwards):
                red.append("names no row (row='<its key>')")
        elif isinstance(key, ast.Constant) and isinstance(key.value, str):
            if key.value.lower() not in self.rows:
                red.append("names row %r, which the model table does not hold" % key.value)
        else:
            self.add(node, "unknown", "invoke_model call's row is no literal, so it cannot be read")
        for text in red:
            self.add(node, "red", "invoke_model call " + text + ".")

    def visit_List(self, node):
        self.argv(node)
        self.generic_visit(node)

    visit_Tuple = visit_List

    def handed_on(self, node):
        """Whether `node` is a parameter that the source's model caller (a function of the file that defines invoke_model) hands on as it was
        given: no default and never assigned in the function. A parameter with a default or one the function assigns is no handed value; it
        is read as any name is, unknown."""
        if not (self.home and isinstance(node, ast.Name)):
            return False
        for names, touched in zip(reversed(self.params), reversed(self.touched)):
            if node.id in names:
                return node.id not in touched
        return False

    def argv_values(self, node, flag):
        """The value of each `flag` of a command line list, as a node: the element after `"--flag"`, or the text of a one-word `"--flag=x"`."""
        found = []
        for index, element in enumerate(node.elts):
            if not (isinstance(element, ast.Constant) and isinstance(element.value, str)):
                continue
            if element.value == flag and index + 1 < len(node.elts):
                after = node.elts[index + 1]
                if isinstance(after, ast.Constant) and isinstance(after.value, str) and after.value.startswith("--"):
                    continue  # a list of flag names (`("--model", "--effort")`), no command line: the next word is another flag, no value
                found.append(after)
            elif element.value.startswith(flag + "="):
                found.append(ast.copy_location(ast.Constant(value=element.value[len(flag) + 1:]), element))
        return found

    def argv(self, node):
        """A list that holds a `--model` or an `--effort` is a model call's command line: each typed value is compared with the row that
        names this file, or the row the function around it names. Typed models and efforts are read as `--flag x` and as `--flag=x`."""
        models, efforts = self.argv_values(node, MODEL_ARGV_FLAG), self.argv_values(node, EFFORT_ARGV_FLAG)
        if not (models or efforts):
            return  # most lists are no command line; named_rows() walks the whole function, so it waits for one that is
        rows = self.by_file.get(self.rel)
        named = self.named_rows()
        if named and rows:
            rows = [(self.rows[key][0].lower(), self.rows[key][1]) for key in named]  # a call that names its row meets that row only
        typed = []
        for nxt in models:
            if self.handed_on(nxt):
                continue  # the one model caller passes the model it was handed; its callers are judged. Any other parameter is no literal
            kind, value = self.resolve(nxt)
            if kind == "unknown":
                self.add(node, "unknown", "`%s` argument's model is no literal, so it cannot be read" % MODEL_ARGV_FLAG)
                continue
            typed.append(str(value).lower())
            if not rows:
                self.add(node, "red", "`%s %s` is a model call, and no row of the model table names this file." % (MODEL_ARGV_FLAG, value))
            elif str(value).lower() not in {model for model, _ in rows}:
                self.add(node, "red", "`%s %s` differs from its row, which says %s." % (MODEL_ARGV_FLAG, value, " or ".join(sorted({model for model, _ in rows}))))
        if models and not efforts and rows and not any(self.handed_on(nxt) for nxt in models):
            problem = untyped_effort_problem([row for row in rows if row[0] in typed] or rows)  # a command line with a model and no effort flag
            if problem:
                self.add(node, "red", "`%s` is typed and `%s` is not, and %s." % (MODEL_ARGV_FLAG, EFFORT_ARGV_FLAG, problem))
        for nxt in efforts:
            if self.handed_on(nxt):
                continue  # the one model caller passes the effort it was handed; its callers are judged
            kind, value = self.resolve(nxt)
            if kind == "unknown":
                self.add(node, "unknown", "`%s` argument's effort is no literal, so it cannot be read" % EFFORT_ARGV_FLAG)
            elif not rows:
                if not models:
                    self.add(node, "red", "`%s %s` is a model call, and no row of the model table names this file." % (EFFORT_ARGV_FLAG, value))
            else:
                held = [row for row in rows if row[0] in typed] or rows
                problem = effort_problem(value, held)
                if problem:
                    self.add(node, "red", "`%s %s` differs from its row: %s." % (EFFORT_ARGV_FLAG, value, problem))

    def named_rows(self):
        """The row keys that a string literal of the function around the call spells; none outside a function."""
        return sorted({n.value.lower() for n in ast.walk(self.scopes[-1]) if isinstance(n, ast.Constant) and isinstance(n.value, str)
                       and n.value.lower() in self.rows}) if self.scopes else []


# THE NAMED EXCEPTIONS (decision agent-model-cap, owner 15:39 CST Dec 12, 2026). A model or effort that code must hold because no pointer
# can work there is one entry: (file, name, why no pointer works, the row it is kept equal to, field). Field "model" or "effort" means the
# file holds the module constant `name`, which this check compares with that field of the row. Field "call scan" means the copy is a call
# or an env value that judge_call_problems compares with the row; this list then holds only that the file, the name and the row exist.
# The one list of them: a copy not on it is no exception.
NO_POINTER_EXCEPTIONS = (
    ("hooks/guard_agent_spawn.py", "JUDGE_FALLBACK_MODEL", "it runs only when neither the pointer's record nor the record beside the code can be read", "judge fallback", "model"),
    ("hooks/guard_agent_spawn.py", "JUDGE_FALLBACK_EFFORT", "it runs only when neither the pointer's record nor the record beside the code can be read", "judge fallback", "effort"),
    ("bin/hook-cap-test", "MODEL", "a stand-alone script that starts its own `claude` run", "hook cap test", "model"),
    ("mods/decision-watch/hooks/register.mjs", "$.model.complete", "a mod runs inside the app and cannot read the table", "decision watch mod", "call scan"),
    ("mods/plain-diff/hooks/register.mjs", "$.model.complete", "a mod runs inside the app and cannot read the table", "plain-diff mod note", "call scan"),
    ("settings.json", "CLAUDE_CODE_SUBAGENT_MODEL", "the app reads the env before any code runs", "CLAUDE_CODE_SUBAGENT_MODEL".lower(), "call scan"),  # the row key is the env name in lower case
)


def exception_problems(rows, entries=NO_POINTER_EXCEPTIONS):
    """One line per NO_POINTER_EXCEPTIONS entry whose file, name or row is gone, and per constant that differs from its row. `rows` is
    judge_call_rows()'s {key: (model, effort)}."""
    record = os.path.join(ROOT, LANE_RECORD)
    problems = []
    for rel, name, _why, key, field in entries:
        path = os.path.join(ROOT, rel)
        row = rows.get(key)
        if row is None:
            problems.append("%s: the named exception %s in %s keeps to row %r, which the model table does not hold." % (record, name, rel, key))
        try:
            with open(path, encoding="utf-8-sig") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError):
            problems.append("%s: the named exception %s names %s, which cannot be read." % (record, name, rel))
            continue
        if field == "call scan":
            if name not in text and not (name == "$.model.complete" and MOD_CALL.search(text)):  # MOD_CALL reads the optional-chain forms too
                problems.append("%s: the named exception %s is gone from %s." % (rel, name, rel))
            continue
        line, value = None, None
        try:
            for node in ast.parse(text).body:
                if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
                    line = node.lineno
                    value = node.value.value if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str) else None
        except (SyntaxError, ValueError):
            pass
        if line is None:
            problems.append("%s: the named exception %s is gone from %s." % (rel, name, rel))
        elif row is not None and str(value).lower() != str(row[0 if field == "model" else 1]).lower():
            problems.append("%s:%d: %s is %r, and its row %r says %r." % (rel, line, name, value, key, row[0 if field == "model" else 1]))
    return problems


def judge_call_problems():
    """([(path:line: text) of each red], [... of each unknown]) of the judge calls, mods and settings.json env copies of this repository."""
    rows, by_file, row_problems = judge_call_rows()
    red, unknown = list(row_problems), []
    if rows is None:
        return red, unknown
    if os.path.realpath(ROOT) == THIS_REPO:  # the list names this repository's files; a fixture tree holds none of them
        red += exception_problems(rows)
    parsed, modules = [], {}
    sources, unread = source_files()
    for rel in unread:
        unknown.append("%s: unknown: this file cannot be read, so its model calls cannot be read." % rel)
    for rel, text in sources:
        if rel.endswith(JS_SUFFIXES):
            for line, model, effort in mod_calls(text):
                where = "%s:%d" % (rel, line)
                named = by_file.get(rel)
                if model is None:
                    unknown.append("%s: unknown: this mod call's model is no string literal, so it cannot be compared with its row." % where)
                elif not named:
                    red.append("%s: this mod call types model %r, and no row of the model table names this file." % (where, model))
                elif model.lower() not in {m for m, _ in named}:
                    red.append("%s: this mod call types model %r, and its row says %s." % (where, model, " or ".join(sorted({m for m, _ in named}))))
                if effort is None:
                    unknown.append("%s: unknown: this mod call's effort is no string literal, so it cannot be compared with its row." % where)
                elif effort is not UNTYPED and not named and model is None:
                    red.append("%s: this mod call types effort %r, and no row of the model table names this file." % (where, effort))
                elif named:
                    held = [row for row in named if model is None or row[0] == str(model).lower()] or named
                    if effort is UNTYPED:
                        problem = untyped_effort_problem(held)
                        if problem:
                            red.append("%s: this mod call passes no effort, and %s." % (where, problem))
                    else:
                        problem = effort_problem(effort, held)
                        if problem:
                            red.append("%s: this mod call types effort %r, and %s." % (where, effort, problem))
            continue
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            unknown.append("%s: unknown: this file does not parse, so its model calls cannot be read." % rel)
            continue
        parsed.append((rel, tree))
        modules.setdefault(os.path.splitext(os.path.basename(rel))[0], constants_of(tree))
    for rel, tree in parsed:
        home = any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "invoke_model" for n in tree.body)
        scan = CallScan(rel, rows, by_file, modules, constants_of(tree), model_aliases(tree), home)
        scan.visit(tree)
        for line, kind, text in sorted(scan.found):
            (red if kind == "red" else unknown).append("%s:%d: %s%s" % (rel, line, "unknown: " if kind == "unknown" else "", text))
    settings = os.path.join(ROOT, "settings.json")
    env = None
    try:
        with open(settings, encoding="utf-8-sig") as handle:
            loaded = json.load(handle)
        env = loaded.get("env") if isinstance(loaded, dict) else None
        if not isinstance(loaded, dict):
            unknown.append("settings.json: unknown: its top level is no object, so its env cannot be read.")
    except FileNotFoundError:
        pass  # a fixture tree holds none; this repository's own settings.json is held to exist by the named exceptions
    except (OSError, ValueError):
        unknown.append("settings.json: unknown: this file cannot be read, so its env model cannot be compared with its row.")
    for name, value in (env.items() if isinstance(env, dict) else ()):
        row = rows.get(name.lower())
        if row and isinstance(value, str) and value.strip().lower() != row[0].lower():
            red.append("settings.json: env %s is %r, and its row of the model table says %s." % (name, value, row[0]))
    return red, unknown


def main(argv) -> int:
    files = argv or sorted(
        glob.glob(os.path.join(ROOT, "agents", "*.md"))
        + glob.glob(os.path.join(ROOT, "skills", "*", "SKILL.md"))
        + [os.path.join(ROOT, LANE_RECORD)]
    )
    bad = 0
    table = _guard.role_model_table(ROOT)  # None when unread: role_list_problems reports that, this rule stands down
    effort_table = _guard.role_effort_table(ROOT)  # None when unread: the effort rule stands down the same way
    for path in files:
        with open(path, encoding="utf-8-sig") as handle:
            text = handle.read()
        if is_lane_record(path):
            problem = lane_effort_problem(text)
            if problem:
                print("%s: %s." % (path, problem))
                bad = 1
        elif frontmatter(text) is None:
            print("%s: frontmatter never closes. Cannot read its model." % path)
            bad = 1
        elif haiku_model(text) and not is_haiku_role(path):
            print("%s: frontmatter sets a model below Sonnet. Sonnet is the floor." % path)
            bad = 1
        elif os.path.basename(os.path.dirname(path)) == "agents":
            for problem in (pin_missing_problem(text), pin_row_problem(text, table), pin_effort_problem(text, effort_table),
                            session_tools_problem(text)):
                if problem:
                    print("%s: %s." % (path, problem))
                    bad = 1
            for line, problem in body_problems(text):
                print("%s:%d: %s" % (path, line, problem))
                bad = 1
    unknown = 0
    if not argv:  # the role lists belong to the whole repository, so a run on named files leaves them alone
        for line in role_list_problems() + round_row_problems():
            print(line)
            bad = 1
        red, vague = judge_call_problems()
        for line in red + vague:
            print(line)
        bad = 1 if red else bad
        unknown = 1 if vague else 0
    return 1 if bad else 2 if unknown else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
