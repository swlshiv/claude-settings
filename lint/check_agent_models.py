#!/usr/bin/env python3
"""Fails if an agent or skill file sets a Haiku model in its frontmatter.

The guard's agent-model-floor rule reads the model a spawn names. An agent file's own
`model:` key names no model in the tool input, so the guard never sees it. This check reads
the files instead. Sonnet is the floor, except for the agent files named in
the guard's HAIKU_ROLES.

    python3 lint/check_agent_models.py [file ...]
    python3 lint/check_agent_models.py --base REF

With `--base REF` it runs only the restated-row reader (restated_row_problems): a line the range REF..HEAD adds or edits that pairs a model
word with a role or round word is red unless it holds `model-row-ok: <reason>`, and the file kinds and shapes that pass are in row_path_exempt
and row_lines (decision agent-model-cap, "The judge rows: one spot"). Exit 1 names each red as path:line, exit 2 is an unreadable base or file.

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

It also reads every model name that lives outside the table (decision agent-model-cap, owner 15:39 CST Dec 12, 2026). A string whose whole
value is a model name or id, in Python, a mod, settings.json or other config text, is red unless a named exception covers it
(NO_POINTER_EXCEPTIONS, the one list: file, name, why no pointer works, the row it equals; a family word that only recognises or ranks a model is
scoped to the constant or function that holds it). A typed `--model haiku` or `model: opus` of a shell, YAML, PowerShell or TOML file is red too.
A bare word that a plain assignment gives to a name with no model hint (`POEM = "haiku"`) is no model name. A live Markdown sentence whose
subject is a role, judge or session and that says which model it runs is red, unless a date, a time of day or a ruling or item cite stands before
it, every model word it states is quoted, or it sits under a history heading. The model record itself, which holds the table, is not read, and an HTML comment ends no sentence. A source, config or Markdown file that cannot be read is unknown (exit 2). A stale exception (its file, word, scope, sentence or row gone) is red.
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
# file holds the module constant `name`, which this check compares with that field of the row. Field "call scan" means the copy is an env
# value or a settings key that settings_name_problems and judge_call_problems compare with the row; this list then holds only that the file,
# the name and the row exist. A row is named as the table writes its first cell, backticks dropped (matched in lower case): OWN_NAME means the
# row whose first cell is the entry's own name, so a setting is not spelled twice.
# Field "word" means the file names the family word to recognise, rank or compare a model, and selects no model for any role or judge, so it
# equals no row (row "-"). Its name is `scope:word`: the module-level constant, or the function (`Class.method`), whose body holds the word.
# A word in any other constant or function of the file is red. The word must be in MODEL_FAMILIES, and the scope must still hold it.
# Field "prose" means the file holds the text `name`, a form that must carry the model word; its row equals the model word in it.
# Field "held" means the file holds the sentence that starts with `name`, and its rewrite waits for the owner's sign-off.
# The one list of them: a copy not on it is no exception. An agent file's `model:` pin and a mod's `$.model.complete` call are no entry: main()
# compares each pin with its role's row, and judge_call_problems compares each mod call with the row that names its file.
OWN_NAME = "its own name"
SETTING_WHY = "the app reads the key before any code runs"


def _words(rel, why, *scopes):
    """The "word" entries of one file: each of `scopes` is (scope, word, ...), one entry per word."""
    return tuple((rel, "%s:%s" % (scope, family), why, "-", "word") for scope, *families in scopes for family in families)


NO_POINTER_EXCEPTIONS = (
    ("hooks/guard_agent_spawn.py", "JUDGE_FALLBACK_MODEL", "it runs only when neither the pointer's record nor the record beside the code can be read", "judge fallback", "model"),
    ("hooks/guard_agent_spawn.py", "JUDGE_FALLBACK_EFFORT", "it runs only when neither the pointer's record nor the record beside the code can be read", "judge fallback", "effort"),
    ("hooks/shared_names.py", "LANE_MODEL", "the lane-start helper prints it and the guard's lane-start rules judge the same value, with no record read there", "lane", "model"),
    ("bin/hook-cap-test", "MODEL", "a stand-alone script that starts its own `claude` run", "hook cap test", "model"),
    ("mods/decision-watch/hooks/register.mjs", "$.model.complete", "a mod runs inside the app and cannot read the table", "decision watch mod", "call scan"),
    ("mods/plain-diff/hooks/register.mjs", "$.model.complete", "a mod runs inside the app and cannot read the table", "plain-diff mod note", "call scan"),
    ("settings.json", "CLAUDE_CODE_SUBAGENT_MODEL", "the app reads the env before any code runs", OWN_NAME, "call scan"),
    ("settings.json", "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", "the app reads the env before any code runs; a Workflow agent runs the agent model", "CLAUDE_CODE_SUBAGENT_MODEL", "call scan"),
    ("settings.json", "fallbackModel", SETTING_WHY, OWN_NAME, "call scan"),
    ("settings.json", "advisorModel", SETTING_WHY, OWN_NAME, "call scan"),
    ("skills/ci-hygiene/SKILL.md", "reviewer:sonnet:", "the merge tool's `--fix-check` value requires the model word", "round:reviewer:fix verifier", "prose"),
    (".claude/CLAUDE.md", "on the owner's own login with model Haiku", "the owner's grant names the model", "measurement probe", "prose"),
) + _words("hooks/call_judge.py", "the Explore spawn judges test a spawn's model field against the models an audit Explore may run and the plain Explore's model",
           ("explore_off_model", "sonnet", "opus"), ("spawn_judged", "haiku")) \
  + _words("hooks/config_watch.py", "it reads settings files for a cap above Sonnet, the ceiling, and compares the name",
           ("first_sight_silent", "sonnet"), ("cap_lift_value", "sonnet"), ("lift_candidate", "sonnet")) \
  + _words("hooks/guard.py", "the guard refuses a Fable spawn by its name", ("judge", "fable")) \
  + _words("hooks/guard_agent_spawn.py", "the guard ranks a spawn's model by family word, ROLE_ROUND_FALLBACK is its built-in copy of the round rows for an unread record, and role_model_one names Sonnet in the remedy for a role with no row",
           ("ROLE_ROUND_FALLBACK", "sonnet"), ("role_hold_verdict", "fable", "opus"), ("role_model_one", "fable", "opus", "sonnet"),
           ("model_spawn_reason", "fable"), ("opus_without_grant", "fable", "opus")) \
  + _words("hooks/guard_model_cap.py", "it reads a settings file for a cap above Sonnet, the ceiling, and compares the name", ("lift_past_deadline", "sonnet")) \
  + _words("hooks/guard_review_policy.py", "it sorts the table's rows by family to compare them with the guard's role lists", ("role_list_drift", "opus", "haiku")) \
  + _words("hooks/guard_rule9.py", "FLOOR_WORD is the family word below the floor, which the floor rule reads", ("FLOOR_WORD", "haiku")) \
  + _words("hooks/local_time.py", "`opus` is the kind of a held model's pass file, which the owner-prompt hook reads", ("override_line", "opus")) \
  + _words("hooks/override.py", "`opus` is the kind and folder of a held model's pass file on disk, and a rename orphans saved holds; the other words rank the families",
           ("ABOVE_SONNET", "haiku", "sonnet"), ("_write_opus", "opus"), ("_end_hold", "opus"), ("_grant_end_word", "opus"), ("grant_model_ask", "opus"),
           ("_read_hold", "opus"), ("model_override", "opus"), ("_take_opus", "opus"), ("_grant_family", "opus"), ("_take_step", "opus"), ("take", "opus")) \
  + _words("hooks/shared_names.py", "MODEL_FAMILIES is the one list of the family words, which every reader above compares with",
           ("MODEL_FAMILIES", "haiku", "sonnet", "opus", "fable")) \
  + _words("hooks/start_session_audit.py", "it flags a lane start on Opus, by the family word", ("lane_opus_without_grant", "opus")) \
  + _words("lint/check_agent_models.py", "this check's floor test reads the family word", ("haiku_model", "haiku")) \
  + _words("merge/merge.py", "REVIEW_GRANTED_FLOOR is the lowest family a granted round may name", ("REVIEW_GRANTED_FLOOR", "haiku"))


def row_model(rows, key):
    """(model, effort) of the table row an exception names, from the judge rows, else the role table (a role such as `lane`), else a
    round row spelled `round:<role>:<round>`, else None. The key is read in lower case."""
    key = key.lower()
    if key in rows:
        return rows[key]
    role = {k.lower(): v for k, v in (_guard.role_model_table(ROOT) or {}).items()}
    if key in role:
        return (role[key], None)
    if key.startswith("round:"):
        _, who, rnd = key.split(":")
        found = (_guard.role_round_table(ROOT) or {}).get((who, rnd))
        return (found, None) if found else None
    return None


def entry_row_key(name, key):
    """The row key an entry is kept equal to: OWN_NAME is the entry's own name."""
    return name if key == OWN_NAME else key


def word_entry(name):
    """(scope, word) of a "word" entry's name `scope:word`; a name with no colon holds a word of no scope."""
    scope, _, word = name.rpartition(":")
    return scope, word


def exception_problems(rows, entries=NO_POINTER_EXCEPTIONS):
    """One line per NO_POINTER_EXCEPTIONS entry whose file, name or row is gone, and per constant that differs from its row. `rows` is
    judge_call_rows()'s {key: (model, effort)}. A "word" entry's file scan is word_problems', a "held" entry's is prose's."""
    record = os.path.join(ROOT, LANE_RECORD)
    problems = []
    for rel, name, _why, key, field in entries:
        key = entry_row_key(name, key)
        if field == "word":
            if word_entry(name)[1] not in MODEL_FAMILIES or not os.path.exists(os.path.join(ROOT, rel)):
                problems.append("%s: the named exception %r in %s is no `scope:word` of a MODEL_FAMILIES word, or its file is gone." % (record, name, rel))
            continue
        path = os.path.join(ROOT, rel)
        row = row_model(rows, key) if field != "held" else None
        if row is None and field != "held":
            problems.append("%s: the named exception %s in %s keeps to row %r, which the model table does not hold." % (record, name, rel, key))
        try:
            with open(path, encoding="utf-8-sig") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError):
            problems.append("%s: the named exception %s names %s, which cannot be read." % (record, name, rel))
            continue
        if field in ("call scan", "prose", "held"):
            if name not in " ".join(text.split()) and not (name == "$.model.complete" and MOD_CALL.search(text)):  # MOD_CALL reads the optional-chain forms too
                problems.append("%s: the named exception %s is gone from %s." % (rel, name, rel))
            elif field == "prose" and row is not None:
                said = MODEL_NAME.search(name)
                if said and said.group().lower() != str(row[0]).lower():
                    problems.append("%s: %s names %s, and its row %r says %s." % (rel, name, said.group(), key, row[0]))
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


# THE MODEL NAMES (decision agent-model-cap, owner 15:39 CST Dec 12, 2026: "if more judges are created and/or anything that refernces a model and
# lives anywhere and NOT in the one shared table, it needs to make us red"). Red is a model name that is not in the table and not on the list.
# Two readers, each on a signal it can read for sure. The code reader takes a string whose whole value is a model name or id (a comment, a
# docstring and a message that mentions a model hold none), in Python, the mods' JavaScript, settings.json and other config text. The prose
# reader takes a sentence of a live Markdown file that says which model a role or judge runs.
FAMILY_ALT = "|".join(MODEL_FAMILIES)
WHOLE_NAME = re.compile(r"^\s*(?:(%s)|claude-(%s)-[\w.-]+)(?:\[\w+\])?\s*$" % (FAMILY_ALT, FAMILY_ALT), re.IGNORECASE)
# copy-of: lint/check_glossary.py: the config suffixes this reader scans, a subset of the suffixes that check reads (SCRIPT); it has no list of its own to read
CONFIG_SUFFIXES = (".json", ".sh", ".yml", ".yaml", ".ps1", ".toml")
QUOTED_NAME = re.compile(r"""(['"])\s*(?:(%s)|claude-(%s)-[\w.-]+)(?:\[\w+\])?\s*\1""" % (FAMILY_ALT, FAMILY_ALT), re.IGNORECASE)
CODE_FIX = "Read its row (judge_model_effort in hooks/guard_agent_spawn.py), or name an exception in NO_POINTER_EXCEPTIONS with why no pointer works."
WORD_FIX = ("If the word only ranks or recognises a model, add its `scope:word` to a `_words(...)` list of NO_POINTER_EXCEPTIONS in "
            "lint/check_agent_models.py (one call per file, its why in the second argument).")


def whole_family(value):
    """The family word of a string whose whole value is a model name or id, else None."""
    found = WHOLE_NAME.match(value) if isinstance(value, str) else None
    return (found.group(1) or found.group(2)).lower() if found else None


# A bare family word (`haiku`) is also a plain English word. A bare word that a statement only assigns to a name with no model hint
# (`POEM = "haiku"`) is text, not a model name: this check reads it as a model on a signal it can read for sure, which is a name, a key
# or an argument that says "model" (or the word's own family), a comparison, a container or any other use. A claude- id is always a model.
MODEL_HINT = re.compile(r"model|judge|llm|family|fallback|default|floor|ceiling|claude|tier|%s" % FAMILY_ALT, re.IGNORECASE)
BOUND_NAME = re.compile(r"""["']?([\w$.-]+)["']?\s*[:=]\s*$""")


def bare_family(value):
    """True when the string's whole value is a bare family word, and no claude- id."""
    found = WHOLE_NAME.match(value) if isinstance(value, str) else None
    return bool(found and found.group(1))


def plain_word_value(before):
    """True when the quoted word that follows `before` (the text of its line up to its opening quote) is bound to a name or key with no
    model hint: `poem = `, `"poem": `. A comparison (`x === `), an argument and a list item are no binding."""
    found = BOUND_NAME.search(before)
    return bool(found) and not MODEL_HINT.search(found.group(1))


def py_literal_hits(text):
    """[(line, family, scope)] of each non-docstring string of a Python source whose whole value is a model name. `scope` is the module-level
    name the string sits under (a constant), else the qualified name of the function or class that holds it (`Class.method`), else None. A bare
    family word that a plain assignment gives to a name with no model hint is no hit (MODEL_HINT). None when the source does not parse."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    skip = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                skip.add(id(first.value))
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Constant) and bare_family(node.value.value):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = [t.id if isinstance(t, ast.Name) else t.attr if isinstance(t, ast.Attribute) else "" for t in targets]
            if names and not any(MODEL_HINT.search(name) for name in names):
                skip.add(id(node.value))
    found = []

    def walk(node, scope):
        for child in ast.iter_child_nodes(node):
            inner = scope
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                inner = child.name if scope is None else "%s.%s" % (scope, child.name)
            elif node is tree and isinstance(child, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                targets = child.targets if isinstance(child, ast.Assign) else [child.target]
                inner = next((t.id for t in targets if isinstance(t, ast.Name)), None)
            if isinstance(child, ast.Constant) and id(child) not in skip and whole_family(child.value):
                found.append((child.lineno, whole_family(child.value), scope))
            walk(child, inner)

    walk(tree, None)
    return sorted(found, key=lambda hit: (hit[0], hit[1], hit[2] or ""))


def js_literal_hits(text):
    """[(line, family, None)] of each string of a JavaScript source whose whole value is a model name, but those inside a `$.model.complete(`
    call, which mod_calls compares with its row. A comment and a template literal are blanked first (js_code_only)."""
    masked, inside = js_code_only(text), []
    for hit in MOD_CALL.finditer(masked):
        end = js_call_end(masked, hit.end() - 1)
        inside.append((hit.start(), end if end is not None else len(masked)))
    found = []
    for hit in re.finditer(r"""(['"])( *)\1""", masked):
        value = text[hit.start() + 1:hit.end() - 1]
        family = whole_family(value)
        if family and not any(a <= hit.start() < b for a, b in inside) and not (bare_family(value) and plain_word_value(line_before(masked, hit.start()))):
            found.append((text.count("\n", 0, hit.start()) + 1, family, None))
    return found


def line_before(text, at):
    """The text of the line of `text` that stands before offset `at`."""
    return text[text.rfind("\n", 0, at) + 1:at]


QUOTE_OPENS = ":=,[{(-\"'"  # what may sit before the quote that opens a string, besides whitespace
JSON_STRING = re.compile(r'"(?:[^"\\\n]|\\.)*"')


def json_value_hits(text):
    """[(line, family, None)] of each JSON string value (a key is no value) whose whole value is a model name, at the line the string opens on.
    `text` is valid JSON, so every quote that opens a token here opens a string."""
    found = []
    for hit in JSON_STRING.finditer(text):
        if text[hit.end():].lstrip()[:1] == ":":
            continue
        value = json.loads(hit.group())
        family = whole_family(value)
        if family and not (bare_family(value) and plain_word_value(line_before(text, hit.start()))):
            found.append((text.count("\n", 0, hit.start()) + 1, family, None))
    return found


def hash_comments_blanked(text):
    """`text` with each `#` comment of a shell, YAML, PowerShell or TOML source blanked to spaces, the newlines and every offset kept. A `#`
    opens a comment at a line start or after whitespace and outside a quoted string, so `$#`, `a#b` and a `#` inside a string open none. A
    quote opens a string only at a value start (QUOTE_OPENS), so the apostrophe of `don't` opens none, and it closes at its line end, so a
    lone quote spoils only its own line (rule building-scanner-respects-strings)."""
    out = []
    for row in text.split("\n"):
        quote, cut, i = "", None, 0
        while i < len(row):
            ch = row[i]
            if quote:
                if ch == "\\" and quote == '"':
                    i += 1
                elif ch == quote:
                    quote = ""
            elif ch in "'\"" and (i == 0 or row[i - 1].isspace() or row[i - 1] in QUOTE_OPENS):
                quote = ch
            elif ch == "#" and (i == 0 or row[i - 1].isspace()):
                cut = i
                break
            i += 1
        out.append(row if cut is None else row[:cut] + " " * (len(row) - cut))
    return "\n".join(out)


# A model name typed with no quote, in a shell, YAML, PowerShell or TOML text: the word after a `--model` flag, and the word after a key or a
# variable whose name holds "model" (`model: opus`, `MODEL=haiku`, `--model=haiku`).
TYPED_WORD = r"(?:(%s)|claude-(%s)-[\w.-]+)(?:\[\w+\])?(?![\w.-])" % (FAMILY_ALT, FAMILY_ALT)
TYPED_FLAG = re.compile(r"(?<![\w-])--model[ \t]+" + TYPED_WORD, re.IGNORECASE)
TYPED_KEY = re.compile(r"(?<![\w.$])[\w.$-]*model[\w.$-]*[ \t]*[:=][ \t]*" + TYPED_WORD, re.IGNORECASE)


def config_literal_hits(rel, text):
    """[(line, family, None)] of each model name in a config file: a JSON value, or a quoted or typed word of a shell, YAML, PowerShell or TOML
    text outside its `#` comments. A bare word that a plain assignment gives to a name with no model hint is no hit (MODEL_HINT). None when a
    JSON file does not parse."""
    if rel.endswith(".json"):
        try:
            json.loads(text)
        except ValueError:
            return None
        return json_value_hits(text)
    masked = hash_comments_blanked(text)
    found = []
    for hit in QUOTED_NAME.finditer(masked):
        family = (hit.group(2) or hit.group(3)).lower()
        if not (hit.group(2) and plain_word_value(line_before(masked, hit.start()))):
            found.append((masked.count("\n", 0, hit.start()) + 1, family, None))
    typed = {}
    for pattern in (TYPED_FLAG, TYPED_KEY):
        for hit in pattern.finditer(masked):
            typed.setdefault(hit.start(1) if hit.group(1) else hit.start(2), (hit.group(1) or hit.group(2)).lower())
    found += [(masked.count("\n", 0, at) + 1, family, None) for at, family in typed.items()]
    return sorted(found)


def name_files():
    """([(relative path, text)], [relative path of each config file that could not be read]) of the files the model-name reader scans:
    source_files() and the config files, minus a test file, a dot folder but .github, node_modules, testing/ and a worktrees folder. A source
    file that cannot be read is source_files()' to list, and judge_call_problems reports it."""
    found = list(source_files()[0])
    unread, seen = [], set()
    for folder, dirs, names in os.walk(ROOT):
        real = os.path.realpath(folder)
        if real in seen:
            dirs[:] = []
            continue
        seen.add(real)
        dirs[:] = sorted(d for d in dirs if (not d.startswith(".") or d in (".github", ".claude")) and d not in SCAN_SKIP_DIRS + ("worktrees",))
        for name in sorted(names):
            rel = rel_path(os.path.join(folder, name))
            if name.endswith(CONFIG_SUFFIXES) and not TEST_FILE.search(rel):
                try:
                    with open(os.path.join(folder, name), encoding="utf-8-sig") as handle:
                        found.append((rel, handle.read()))
                except (OSError, UnicodeDecodeError):
                    unread.append(rel)
    return found, unread


def model_name_problems(rows, entries=NO_POINTER_EXCEPTIONS):
    """([red lines], [unknown lines]) of the model names outside the table. A name is covered by a "model" or "effort" constant it sits under
    (exception_problems compares it with its row), by a "word" entry for its file, its scope (the constant or function that holds it) and its
    family, or, in settings.json, by a "call scan" entry for its key (settings_name_problems). A "word" entry whose word is gone from its
    scope is red too."""
    words = {(rel,) + word_entry(name) for rel, name, _w, _r, field in entries if field == "word"}
    constants = {(rel, name) for rel, name, _w, _r, field in entries if field in ("model", "effort")}
    red, unknown, seen = [], [], set()
    files, unread = name_files()
    for rel in unread:
        unknown.append("%s: unknown: this file cannot be read, so its model names cannot be read." % rel)
    for rel, text in files:
        if rel.split("/")[0] == "tests":  # a fixture's model names are the test-author's
            continue
        if rel == "settings.json":
            red += settings_name_problems(rows, text, entries)
            continue
        hits = py_literal_hits(text) if rel.endswith(".py") or ("." not in os.path.basename(rel) and rel.startswith("bin/")) else \
            js_literal_hits(text) if rel.endswith(JS_SUFFIXES) else config_literal_hits(rel, text)
        if hits is None:
            unknown.append("%s: unknown: this file does not parse, so its model names cannot be read." % rel)
            continue
        for line, family, scope in hits:
            if scope == "NO_POINTER_EXCEPTIONS" or scope and (rel, scope) in constants:  # the list is the store of the exceptions
                continue
            if (rel, scope or "", family) in words:
                seen.add((rel, scope or "", family))
            else:
                red.append("%s:%d: names the model %r%s outside the table. %s" % (rel, line, family, " in %s" % scope if scope else "", CODE_FIX + " " + WORD_FIX))
    for rel, scope, family in sorted(words - seen):
        red.append("%s: the named exception %s%s is gone from %s, so its entry is stale." % (rel, scope + ":" if scope else "", family, rel))
    return red, unknown


def settings_name_problems(rows, text, entries):
    """One line per model name of settings.json that no "call scan" entry names by its key, and per name that differs from its row. An env key
    that is a row of its own is left to judge_call_problems, which compares every env value with its row; a top-level key is compared here,
    since nothing else reads it."""
    try:
        data = json.loads(text)
    except ValueError:
        return []
    named = {name: entry_row_key(name, key) for rel, name, _w, key, field in entries if rel == "settings.json" and field == "call scan"}
    pairs = [(name, value, True) for name, value in (data.get("env") or {}).items()] if isinstance(data.get("env"), dict) else []
    for name, value in data.items():
        pairs += [(name, item, False) for item in (value if isinstance(value, list) else [value])]
    problems = []
    for name, value, in_env in pairs:
        if not whole_family(value):
            continue
        key = named.get(name)
        row = row_model(rows, key) if key else None
        if key is None:
            problems.append("settings.json: %s names the model %r outside the table. %s" % (name, value, CODE_FIX))
        elif row is not None and (not in_env or name.lower() not in rows) and value.strip().lower() != str(row[0]).lower():
            problems.append("settings.json: %s is %r, and its row %r says %s." % (name, value, key, row[0]))
    return problems


# THE LIVE PROSE. A sentence of a live Markdown file that says which model a role, a judge or a session runs is red: the table says it, so the
# sentence points at the table. It counts only when a role, a judge or a session is the subject of the statement: `the refuter runs Opus`, `the
# judge is Haiku`, `reviewers move to Sonnet`, `the refuter model is Opus`, or `Opus runs only for Plan`. A model word with no such subject
# (`its tests pass on Opus 4.6`, `output on Haiku is shorter`, `a haiku poem`) is no statement. A sentence passes when a date, a time of day or a
# ruling or item cite stands BEFORE the statement (a sentence that opens with its date says what was ruled then), when every model word of the
# statement sits inside a quote (a quoted word excuses only itself), or when it sits under a history heading. A cite after the statement excuses nothing: `Reviewers run Opus (item 127).` is a live rule. A
# model word inside a hyphenated slug (`haiku-prompt-hooks`) is no model name, and a code span of typed words (`opus builders 2h`) is the owner's
# own wording, not a statement.
PROSE_KIND_NOUNS = ("judge", "session", "agent", "call", "advisor")  # the subjects that are no row's name: a judge, a session, an agent
# The catch-all agent's name (agents/claude.md) is the product's own name in prose: `Claude runs Opus 4.6 on the benchmark` names no role.
# The table's `general-purpose, claude` row still reaches the prose through its first word.
PROSE_BARE_NAMES_OUT = ("claude",)


def prose_role_names():
    """The role words of the live prose, read from the repository: the names of agents/*.md, the model table's rows, the first cell of each judge
    row and the non-numeric round rows, each with a space or a hyphen between its words, and the subject nouns of PROSE_KIND_NOUNS. A row's own
    case is kept when it opens with a capital (`Plan`, `Explore`), since `plan` and `explore` are also plain verbs. [(words, case-sensitive?)]."""
    found = {}
    names = [os.path.splitext(os.path.basename(path))[0] for path in glob.glob(os.path.join(THIS_REPO, "agents", "*.md"))]
    table = _guard.role_model_table(THIS_REPO) or {}
    names += list(table)
    try:
        names += [key.split(",")[0] for key in (judge_call_rows()[0] or {})]
        names += [rnd for _who, rnd in (_guard.role_round_table(THIS_REPO) or {}) if not rnd.isdigit()]
    except OSError:
        pass
    for name in names + list(PROSE_KIND_NOUNS):
        name = name.strip()
        if len(name) < 3 or "_" in name or "model" in name.lower() or name.lower() in MODEL_FAMILIES or name.lower() in PROSE_BARE_NAMES_OUT:
            continue
        words = re.split(r"[\s-]+", name)
        for spelled in [words] + ([words[:-1]] if len(words) > 1 and words[-1].lower() == "session" else []):  # `arbiter session` is said `the arbiter`
            key = " ".join(spelled).lower()
            if not found.get(key, (0, False))[1]:  # a capital spelling is kept as the table writes it
                found[key] = (spelled, name[0].isupper())
    return sorted(found.values(), key=lambda item: (-len(item[0]), item[0]))


def prose_roles_pattern():
    """The alternation of prose_role_names, a plural allowed, a space or a hyphen between words."""
    parts = []
    for words, exact in prose_role_names():
        text = r"[- ]".join(re.escape(word) for word in words) + "s?"
        parts.append("(?-i:%s)" % text if exact else text)
    return "(?:%s)" % "|".join(parts)


PROSE_ROLES = prose_roles_pattern()
PROSE_MODEL = r"(?:claude-(?:%s)-[\w.-]+|(?<![\w-])(?:%s)(?![\w-]))" % (FAMILY_ALT, FAMILY_ALT)
# A model word that ends the statement (or its version, `Opus 4.6`) and is no modifier: `runs Opus.` and `runs Opus 4.6 at high effort` state a
# model, `uses Opus tokens` and `run Haiku evals` do not.
PROSE_STATED = (PROSE_MODEL + r"(?:\s+\d+(?:[.-]\d+)*)?(?=\s*(?:[,;:!?)(]|\.(?!\d)|$)|\s+(?:at|on|from|through|for|with|only|by|in|when|unless|if|as|and|or|too|"
                r"itself|per|until|after|before|then|to|via|except|but|because|since|while|so|whose|which|that|is|are|once|where)\b)")
# The subject: one role, or a list of them ("the designer, the refuter", "Plan and the refuter"), then the model slot a statement may name
# ("the refuter model is", "the refuter's model is").
PROSE_LINK = r"(?:\s*,\s*(?:(?:and|or)\s+)?|\s+(?:and|or)\s+)(?:(?:the|a|an|each|every|its)\s+)?"
PROSE_SUBJECT = r"\b%s\b[`)]*(?:%s%s\b[`)]*)*" % (PROSE_ROLES, PROSE_LINK, PROSE_ROLES)
PROSE_SLOT = r"(?:'s)?(?:\s+model)?"
# A relative clause between the subject and its verb: "the refuter, which run Opus", "an Explore whose brief carries the marker may run Opus".
PROSE_RELATIVE = r"(?:,?\s+(?:which|who|that|whose)\b[^.;!?]{0,120}?)?"
# The verbs that give a subject a model. Present tense only: a past one ("ran on Haiku") reports what happened and is no live rule.
PROSE_VERBS = (r"(?:(?:(?:may|can|must|will|shall|should)\s+)?runs?(?:\s+itself)?(?:\s+(?:on|only))*"
               r"|(?:is|are)(?:\s+(?:set|pinned)\s+(?:to|at)|\s+on|\s+at|\s+to)?"
               r"|(?:lifts?|takes?|uses?|gets?|keeps?|needs?|stays?|defaults?|pins?|moves?|switch(?:es)?|goes|go|drops?)(?:\s+(?:on|to|at|only))?)")
PROSE_STATES = tuple(re.compile(pattern, re.IGNORECASE) for pattern in (
    r"%s%s%s\s+%s\s+%s" % (PROSE_SUBJECT, PROSE_RELATIVE, PROSE_SLOT, PROSE_VERBS, PROSE_STATED),
    r"%s[^.;!?]{0,100}?[,;]\s*and\s+(?:then\s+)?%s\s+%s" % (PROSE_SUBJECT, PROSE_VERBS, PROSE_STATED),
    r"\bmodel\s+of\s+(?:the\s+)?%s\s+(?:is|are|stays)\s+%s" % (PROSE_SUBJECT, PROSE_STATED),
    r"%s\s+(?:runs?|is(?:\s+used)?|is\s+allowed|stays)\s+(?:only\s+)?(?:for|in|on)\s+(?:the\s+)?%s" % (PROSE_MODEL, PROSE_SUBJECT),
    r"%s\s*[:(]\s*%s" % (PROSE_SUBJECT, PROSE_STATED),
    r"\b(?:spawn|send|start|launch|run|use|set|put)s?\b[^.;!?]{0,60}?%s\s+(?:on|at)\s+%s" % (PROSE_SUBJECT, PROSE_STATED),
    r"%s[^.;!?]{0,200}?\b(?:with|set\s+to|setting)\s+(?:the\s+)?model\s+%s" % (PROSE_SUBJECT, PROSE_STATED),
))
# A pronoun is a subject only when a role, a judge or a session stands before it in the same paragraph, list item or table row ("Explore ... agent.
# It runs Haiku.").
PROSE_PRONOUN = re.compile(r"\b(?:it|they)\s+%s\s+%s" % (PROSE_VERBS, PROSE_STATED), re.IGNORECASE)
PROSE_ANY_ROLE = re.compile(r"\b%s\b" % PROSE_ROLES, re.IGNORECASE)
PROSE_MONTH = "(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
HISTORY_SIGNAL = re.compile(r"\b20\d\d-\d\d-\d\d\b|\b%s \d{1,2}\b|\b\d{1,2}:\d\d\b|\bruling\b|\bR\d+\b|\bitem \d+" % PROSE_MONTH)
QUOTED = re.compile(r'"[^"]*"')
HISTORY_HEADING = re.compile(r"history|incident|measure|owner's words|quote|observed|trial|evidence", re.IGNORECASE)
HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
TYPED_PHRASE = re.compile(r"`[a-z]+(?: [\w]+)+`")
FENCE_LINE = re.compile(r"^\s*(`{3,}|~{3,})")
PROSE_SKIP_KINDS = ("debts", "debt-notes", "notes", "plans")  # layout kinds that are work records, not live prose
PROSE_FIX = "Say it by pointing at the row (`agent-model-cap`), or name an exception in NO_POINTER_EXCEPTIONS with why no pointer works."


def prose_sentences(text):
    """[(line, sentence, history heading?, text before it in its chunk)] of the body of a Markdown file: its sentences outside fenced code,
    frontmatter and HTML comments."""
    lines, fenced = [], False
    for row in HTML_COMMENT.sub(lambda hit: re.sub(r"[^\n]", " ", hit.group()), text).splitlines():  # a rule's `<!-- rule:x -->` is no text, and ends no sentence
        if FENCE_LINE.match(row):
            fenced = not fenced
            lines.append("")
        else:
            lines.append("" if fenced else row)
    heading, found = False, []
    for first, chunk in body_chunks("\n".join(lines)):
        if chunk.lstrip().startswith("#"):
            heading = bool(HISTORY_HEADING.search(chunk))
            continue
        for hit in SENTENCE.finditer(chunk):
            found.append((first + chunk.count("\n", 0, hit.start()), hit.group(), heading, chunk[:hit.start()]))
    return found


def prose_states_model(sentence, before=""):
    """True when the sentence says a role, judge or session runs a model, and no signal that it is history stands before the statement.
    `before` is the text of its paragraph, list item or table row that stands ahead of it, where a pronoun finds its role."""
    plain = TYPED_PHRASE.sub(" ", " ".join(sentence.split()))
    states = [hit for hit in (pattern.search(plain) for pattern in PROSE_STATES) if hit]
    states += [hit for hit in PROSE_PRONOUN.finditer(plain) if PROSE_ANY_ROLE.search(TYPED_PHRASE.sub(" ", before) + " " + plain[:hit.start()])]
    quoted = [quote.span() for quote in QUOTED.finditer(plain)]
    # A quoted model word excuses only the statement whose model words all sit inside quotes: `Reviewers run Opus; the row says "sonnet".` states Opus.
    states = [hit for hit in states if not all(any(a <= hit.start() + word.start() < b for a, b in quoted)
                                               for word in re.finditer(PROSE_MODEL, hit.group(), re.IGNORECASE))]
    if not states:
        return False
    return not HISTORY_SIGNAL.search(plain[:min(hit.start() for hit in states)])


def prose_files():
    """The relative paths of the live Markdown files: every .md file but a symlink, a test or worktrees folder, a generated page, a layout
    kind in PROSE_SKIP_KINDS, the model record (the one table, the one home that says a model), and a dot folder but .claude."""
    from hook_catalog import is_generated_page  # noqa: E402  the generator's one list of the pages it writes
    skip = tuple(layout.path(ROOT, kind) for kind in PROSE_SKIP_KINDS)
    found = []
    for folder, dirs, names in os.walk(ROOT):
        dirs[:] = sorted(d for d in dirs if (not d.startswith(".") or d == ".claude") and d not in ("node_modules", "worktrees", "tests", "testing"))
        for name in sorted(names):
            path = os.path.join(folder, name)
            rel = rel_path(path)
            if (name.endswith(".md") and not os.path.islink(path) and not is_generated_page(rel) and not is_lane_record(path)
                    and not any(rel == prefix or rel.startswith(prefix + "/") for prefix in skip)):
                found.append(rel)
    return found


def prose_model_problems(entries=NO_POINTER_EXCEPTIONS):
    """([red lines], [unknown lines]): one red per live sentence that states a role's, judge's or session's model, and per "held" or "prose"
    entry that nothing needs now; one unknown per Markdown file that cannot be read. A sentence an entry of its file names (its text holds the
    entry's name) is that entry's."""
    named = [(rel, name) for rel, name, _w, _r, field in entries if field in ("prose", "held")]
    red, unknown, used = [], [], set()
    for rel in prose_files():
        try:
            with open(os.path.join(ROOT, rel), encoding="utf-8-sig") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError):
            unknown.append("%s: unknown: this file cannot be read, so its sentences cannot be read." % rel)
            continue
        for line, sentence, history, before in prose_sentences(text):
            if history or not prose_states_model(sentence, before):
                continue
            owner = next(((r, n) for r, n in named if r == rel and n in " ".join(sentence.split())), None)
            if owner:
                used.add(owner)
            else:
                red.append("%s:%d: says which model a role or judge runs: %r. %s" % (rel, line, " ".join(sentence.split())[:90], PROSE_FIX))
    for rel, name in sorted(set(named) - used):
        red.append("%s: the named exception %r no longer matches a sentence of %s, so its entry is stale." % (rel, name, rel))
    return red, unknown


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
    if os.path.realpath(ROOT) == THIS_REPO:  # the list names this repository's files
        names_red, names_unknown = model_name_problems(rows)
        red += names_red
        unknown += names_unknown
        prose_red, prose_unknown = prose_model_problems()
        red += prose_red
        unknown += prose_unknown
    return red, unknown


# THE RESTATED ROW (`--base REF`). A line a range adds or edits that pairs a model word with a role or round word is the table's row said again,
# and it goes stale the day the row moves (decision agent-model-cap, "The judge rows: one spot"). Only the lines of the range are read, so old
# prose is no debt. A line passes with `model-row-ok: <reason>`; the paths and shapes below are the named departures from "every line".
ROW_MARKER = re.compile(r"""model-row-ok:(?!\s*(?:"\s*"|'\s*'|\u201c\s*\u201d|\u2018\s*\u2019))(?:(?!-->|\*/|\|).)*\w""")  # a reason is a word before any comment closer or table pipe, and empty quotes are none
ROUND_WORD = r"(?:rounds?(?:\s+\d+)?|tier|fix[- ]verifier)"
ROW_ROLE = re.compile(r"(?<![\w-])(?:%s|%s)(?![\w-])" % (PROSE_ROLES, ROUND_WORD), re.IGNORECASE)
ROW_MODEL = re.compile(PROSE_MODEL, re.IGNORECASE)
ROW_WORD = re.compile(r"[\w'-]+")
ROW_NEAR = 3  # words allowed between the model word and the role or round word
ROW_QUOTE = re.compile(r'"[^"]*"|\u201c[^\u201d]*\u201d')
ROW_HEADING = re.compile(r"^\s{0,3}#{1,6}\s")
ROW_LIST_MARK = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?")
ROW_BINARY = (".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".woff", ".woff2", ".ttf", ".zip", ".gz", ".mp4", ".mov", ".webp", ".icns")
ROW_SKIP_KINDS = tuple(kind for kind in PROSE_SKIP_KINDS if kind != "plans")  # the work records of incident history; plans are read
ROW_FIX = "Point at the row (decision `agent-model-cap`), or add `model-row-ok: <reason>` on the line."


def row_path_exempt(rel):
    """True for the one home of the table, a file that is its own reader (an agent file, a skill, settings), a test, a lane record, a generated page
    and a work record of the notes, debts and debt-notes layout kinds."""
    from hook_catalog import is_generated_page  # noqa: E402  the generator's one list of the pages it writes
    parts = rel.split("/")
    return (is_lane_record(os.path.join(ROOT, rel)) or parts[0] in ("agents", "skills") or rel == "settings.json" or bool(TEST_FILE.search(rel))
            or any(part in ("tests", "testing") for part in parts[:-1]) or rel == "hooks/mutate_guard.py" or is_generated_page(rel)
            or any(rel == prefix or rel.startswith(prefix + "/") for prefix in (layout.path(ROOT, kind) for kind in ROW_SKIP_KINDS)))


def row_line_states(line):
    """True when the line says a model beside a role or round word: within ROW_NEAR words either way, or anywhere in one table row. A model word
    inside a quote that a date, time or ruling cite stands before is a dated owner quote, and is no model word here."""
    models = []
    for found in ROW_MODEL.finditer(line):
        quote = next((q for q in ROW_QUOTE.finditer(line) if q.start() <= found.start() < q.end()), None)
        if not (quote and HISTORY_SIGNAL.search(line[:quote.start()])):
            models.append(found)
    roles = [found for found in ROW_ROLE.finditer(line)]
    if line.lstrip().startswith("|") and models and roles:
        return True
    for model in models:
        for role in roles:
            if role.end() <= model.start():
                between = line[role.end():model.start()]
            elif model.end() <= role.start():
                between = line[model.end():role.start()]
            else:
                continue
            if len(ROW_WORD.findall(between)) <= ROW_NEAR:
                return True
    return False


def row_covered(rel, line):
    """True when a NO_POINTER_EXCEPTIONS entry of this file, a prose or held one, names a phrase the line holds."""
    flat = " ".join(line.split())
    return any(r == rel and field in ("prose", "held") and name in flat for r, name, _w, _r, field in NO_POINTER_EXCEPTIONS)


def row_lines(rel, text, added, plan):
    """[(line number, text)] of the added lines of one file that restate a row."""
    from check_plan_refuter import REFUTER  # noqa: E402  a Refuter line of a plan is its own record of a role's model
    lines = text.splitlines()
    markdown = rel.endswith(".md")
    history, fenced, found = False, False, []
    for number, line in enumerate(lines, 1):
        if markdown:
            if FENCE_LINE.match(line):
                fenced = not fenced
            elif not fenced and ROW_HEADING.match(line):
                history = bool(HISTORY_HEADING.search(line))
        if number not in added or history and markdown:
            continue
        if ROW_MARKER.search(line) or not row_line_states(line):
            continue
        if plan and REFUTER.match(ROW_LIST_MARK.sub("", line, count=1)):
            continue
        if THIS_REPO == os.path.realpath(ROOT) and row_covered(rel, line):
            continue
        found.append((number, line))
    return found


def restated_row_problems(base):
    """(exit code) of the range check: prints one `path:line: restated model row` per red line and one `unknown:` per unread file or base."""
    import check_comment_narration as narration
    plans = layout.path(ROOT, "plans")

    def classify(rel):
        return None if rel.endswith(ROW_BINARY) or row_path_exempt(rel) else "text"

    try:
        changed = narration.added_lines(base, None, cwd=ROOT, classify=classify)
        unseen = narration.unseen_files(base, classify, cwd=ROOT)
    except narration.Unread as error:
        print("unknown: %s (base %s)" % (" ".join(str(error).split()), base))
        return 2
    red, unknown = [], ["unknown: %s: %s" % row for row in unseen]
    for rel, (_kind, added) in sorted(changed.items()):
        if not added:
            continue
        try:
            with open(os.path.join(ROOT, rel), encoding="utf-8-sig") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError):
            unknown.append("unknown: %s: this file cannot be read, so its added lines cannot be read." % rel)
            continue
        plan = rel == plans or rel.startswith(plans + "/")
        for number, line in row_lines(rel, text, added, plan):
            red.append("%s:%d: restated model row: %s. %s" % (rel, number, " ".join(line.split())[:90], ROW_FIX))
    for row in red + unknown:
        print(row)
    return 1 if red else 2 if unknown else 0


def main(argv) -> int:
    if argv[:1] == ["--base"]:
        if len(argv) != 2:
            print("usage: check_agent_models.py --base REF")
            return 2
        return restated_row_problems(argv[1])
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
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
