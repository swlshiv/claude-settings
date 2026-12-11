#!/usr/bin/env python3
"""The one reader of the message text a call sends. A guard asks it what a tool call says to another session.

send_texts(payload) -> list[str]. The payload is a PreToolUse hook payload (tool_name, tool_input, cwd). The result is
the text each send in the call carries, else []. Standard library only; a payload it cannot read gives [] and no raise.

Sends it reads:
- SendMessage and the two send_message tools: the text field named in answered_claims.TEXT_FIELDS, the one home. The
  create_session prompt is in that table too, and is no message to a running session, so it is left out.
- A Bash or PowerShell command that runs `mail send` (bin/mail, mail, mail.cmd, past env assignments or python): its
  body, which is a heredoc, a here-string, a piped echo or printf, or the file of `--body-file <path>`. The `--to`
  address and the other options are never part of the body. A command that only quotes the words runs no send.

The command is split with shlex, so a quoted `mail send` or `<<EOF` is one word and no command. A `--body-file` path is
read against the payload's cwd and at most BODY_LIMIT bytes, so a hook never reads a large file or the wrong tree.
"""
import os
import re
import shlex
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from answered_claims import TEXT_FIELDS  # noqa: E402  the send tools and their text fields (the one home)
from shared_names import REMOTE_SERVER  # noqa: E402  the one home of the remote tool prefix

SEND_FIELDS = {tool: field for tool, field in TEXT_FIELDS.items() if tool != REMOTE_SERVER + "__create_session"}
SHELL_TOOLS = ("Bash", "PowerShell")
BODY_LIMIT = 64 * 1024
MAIL_COMMANDS = ("mail", "mail.cmd")
INTERPRETER = re.compile(r"python[\d.]*")  # `python3 bin/mail send` runs the mail script
SEGMENT_CHARS = frozenset(";&|()\n")  # shlex joins a run of these into one token, such as "|\n" or "&&"
STDOUT_REDIRECTS = (">", ">>", ">&", "&>", "&>>")
# A numbered fd redirect (2>&1, 3>file) is no word of the command. A quoted string is kept whole so one inside is not cut.
FD_REDIRECT = re.compile(r"""("(?:\\.|[^"\\])*"|'[^']*')|(?<![\w])[2-9]>(?:&\d+|>?\s*[^\s|;&<>()]+)""")


def send_texts(payload):
    """The text each send of the call carries, in order; [] for no send or a payload that cannot be read."""
    if not isinstance(payload, dict):
        return []
    tool, tool_input = payload.get("tool_name"), payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return []
    if tool in SEND_FIELDS:
        text = tool_input.get(SEND_FIELDS[tool])
        return [text] if isinstance(text, str) and text else []
    command = tool_input.get("command")
    if tool in SHELL_TOOLS and isinstance(command, str) and "send" in command:
        cwd = payload.get("cwd")
        return mail_send_bodies(command, cwd if isinstance(cwd, str) else "", tool == "PowerShell")
    return []


def _tokens(chunk):
    """The shell words and separators of one chunk of command text; ValueError when a quote is left open."""
    lex = shlex.shlex(FD_REDIRECT.sub(lambda m: m.group(1) or "", chunk), posix=True, punctuation_chars=";&|<>()\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    return list(lex)


def _segments(command):
    """The command's simple commands as dicts: words, piped (stdin comes from the command before), here (the heredoc
    and here-string bodies fed to it) and to_file (stdout goes to a file). A line whose quote is open joins the next
    line. Empty when the quoting never closes."""
    lines, segments, i = re.sub(r"\\\r?\n", " ", command).split("\n"), [], 0
    new = lambda piped: {"words": [], "piped": piped, "here": [], "to_file": False}  # noqa: E731
    cur = new(False)
    while i < len(lines):
        chunk, i = lines[i], i + 1
        while True:
            try:
                tokens = _tokens(chunk)
                break
            except ValueError:
                if i >= len(lines):
                    return []
                chunk, i = chunk + "\n" + lines[i], i + 1
        j = 0
        while j < len(tokens):
            tok = tokens[j]
            if set(tok) <= SEGMENT_CHARS:
                if cur["words"] or cur["here"]:
                    segments.append(cur)
                cur = new(tok.strip("\n") == "|")
            elif tok == "<<" and j + 1 < len(tokens):
                # `<<-` strips leading tabs from the terminator line; a plain terminator must be the whole line.
                dashed, term = tokens[j + 1].startswith("-"), tokens[j + 1].lstrip("-")
                body = []
                while i < len(lines) and (lines[i].rstrip("\r").lstrip("\t") if dashed else lines[i].rstrip("\r")) != term:
                    body.append(lines[i])
                    i += 1
                i += 1
                cur["here"].append("\n".join(body))
                j += 1
            elif tok == "<<<" and j + 1 < len(tokens):
                cur["here"].append(tokens[j + 1])
                j += 1
            elif tok in STDOUT_REDIRECTS + ("<", "<&") and j + 1 < len(tokens):
                cur["to_file"] = cur["to_file"] or tok in STDOUT_REDIRECTS
                j += 1
            else:
                cur["words"].append(tok)
            j += 1
        if cur["words"] or cur["here"]:
            segments.append(cur)
            cur = new(False)
    return segments


def _send_args(words):
    """The words after `send` when `words` run the mail script's send, past env assignments or a python interpreter; else None."""
    while words and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0]):
        words = words[1:]
    if words and INTERPRETER.fullmatch(os.path.basename(words[0])):
        words = words[1:]
        while words and words[0].startswith("-"):  # interpreter flags only; the script's own options stay, `--body-file` among them
            words = words[1:]
    if len(words) >= 2 and os.path.basename(words[0].replace("\\", "/")) in MAIL_COMMANDS and words[1] == "send":
        return words[2:]
    return None


def _body_file_arg(args):
    """The value of `--body-file` in the send's arguments, else None."""
    for n, word in enumerate(args):
        if word == "--body-file":
            return args[n + 1] if n + 1 < len(args) else None
        if word.startswith("--body-file="):
            return word.partition("=")[2]
    return None


def _read_body_file(path, cwd):
    """The file's text up to BODY_LIMIT bytes; "" when it is missing, unreadable, or a relative path has no cwd to read against."""
    path = os.path.expanduser(path)
    if not os.path.isabs(path):
        if not cwd:
            return ""
        path = os.path.join(cwd, path)
    try:
        with open(path, "rb") as f:
            return f.read(BODY_LIMIT).decode("utf-8", errors="replace")
    except OSError:
        return ""


def mail_send_bodies(command, cwd, powershell=False):
    """The body text of each `mail send` the command runs. A `--body-file` path wins over a heredoc, here-string or
    pipe, because the mail script reads that file; `--body-file -` takes the heredoc or pipe."""
    if powershell:
        command = command.replace("\\", "/")  # shlex reads a backslash as an escape, which would eat `bin\mail.cmd`
    segments, bodies = _segments(command), []
    for n, seg in enumerate(segments):
        args = _send_args(seg["words"])
        if args is None:
            continue
        path = _body_file_arg(args)
        if path and path != "-":
            body = [_read_body_file(path, cwd)]
        else:
            body = list(seg["here"])
            before = segments[n - 1] if n and seg["piped"] else None
            if not body and before and not before["to_file"]:
                if before["here"]:
                    body = before["here"]
                elif before["words"] and os.path.basename(before["words"][0]) in ("echo", "printf"):
                    body = [" ".join(w for w in before["words"][1:] if not re.fullmatch(r"-[neE]+", w))]
        bodies.extend(text for text in body if text)
    return bodies
