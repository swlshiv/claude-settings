#!/usr/bin/env python3
"""The one reader of the message text a call sends. A guard asks it what a tool call says to another session.

send_texts(payload) -> list[str]. The payload is a PreToolUse hook payload (tool_name, tool_input, cwd). The result is
the text each send in the call carries, else []. Standard library only; a payload it cannot read gives [] and no raise.

Sends it reads:
- SendMessage and the two send_message tools: the text field named in answered_claims.TEXT_FIELDS, the one home. The
  create_session prompt is in that table too, and is no message to a running session, so it is left out.
- A Bash or PowerShell command that runs `mail send` (bin/mail, mail, mail.cmd, past env assignments, `timeout` or
  python): its body, which is a heredoc, a here-string, a file on stdin (`< file`, `cat file |`), a piped echo or printf,
  a PowerShell here-string, or the file of `--body-file <path>`. argparse takes any prefix of `--body-file` from `--b`
  up, so `--body <path>` and `--body=<path>` name it too. The `--to` address and the other options are never part of
  the body. A command that only quotes the words runs no send.

body_unreadable(payload) -> bool is True when a mail send names a body file that cannot be read. send_texts still gives
no text for it; a guard chooses whether to fail closed.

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
STDIN_PATHS = ("-", "/dev/stdin", "/dev/fd/0")  # a --body-file value that means the heredoc or pipe, not a file
BODY_FLAG = "--body-file"
DURATION = re.compile(r"\d+(\.\d+)?[smhd]?")
PRINTF_SPEC = re.compile(r"%(?:%|[-+ #0]*\d*(?:\.\d+)?[a-zA-Z])")
ESCAPE = re.compile(r"\\(x[0-9a-fA-F]{1,2}|[0-7]{1,3}|.)", re.S)
ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "a": "\a", "b": "\b", "f": "\f", "v": "\v", "e": "\x1b", "\\": "\\",
           '"': '"', "'": "'"}
# A PowerShell here-string is literal text over several lines; it is made a quoted printf so the shell lexer reads it whole.
HERE_STRING = re.compile(r"@'[ \t]*\r?\n(.*?)\r?\n'@|@\"[ \t]*\r?\n(.*?)\r?\n\"@", re.S)
WORD_START = frozenset(" \t\r\n;&|()")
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
    call = _shell_command(payload)
    return mail_send_bodies(*call) if call else []


def _strip_comments(text):
    """The text without shell comments: a `#` that starts a word outside quotes runs to the end of its line. shlex's own
    commenters read a `#` inside a word (`--re abc#1`) as a comment too, which hid the heredoc after it."""
    out, quote, i = [], "", 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and quote != "'" and i + 1 < len(text):
            out.append(text[i:i + 2])
            i += 2
            continue
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        elif ch == "#" and (not out or out[-1] in WORD_START):
            end = text.find("\n", i)
            i = len(text) if end < 0 else end
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _tokens(chunk):
    """The shell words and separators of one chunk of command text; ValueError when a quote is left open."""
    chunk = FD_REDIRECT.sub(lambda m: m.group(1) or "", _strip_comments(chunk))
    lex = shlex.shlex(chunk, posix=True, punctuation_chars=";&|<>()\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    return list(lex)


def _segments(command):
    """The command's simple commands as dicts: words, piped (stdin comes from the command before), here (the heredoc
    and here-string bodies fed to it), stdin_file (the path of `< file`) and to_file (stdout goes to a file). A line
    whose quote is open joins the next line. Empty when the quoting never closes."""
    lines, segments, i = re.sub(r"\\\r?\n", " ", command).split("\n"), [], 0
    new = lambda piped: {"words": [], "piped": piped, "here": [], "stdin_file": "", "to_file": False}  # noqa: E731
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
                if tok == "<":
                    cur["stdin_file"] = tokens[j + 1]
                j += 1
            else:
                cur["words"].append(tok)
            j += 1
        if cur["words"] or cur["here"]:
            segments.append(cur)
            cur = new(False)
    return segments


def _skip_timeout(words):
    """`timeout [flags] <duration>` runs the words after it, so they are the command."""
    if words and os.path.basename(words[0]) == "timeout":
        words = words[1:]
        while words and words[0].startswith("-"):
            flag, words = words[0], words[1:]
            if flag in ("-s", "-k", "--signal", "--kill-after") and words:
                words = words[1:]
        if words and DURATION.fullmatch(words[0]):
            words = words[1:]
    return words


def _send_args(words):
    """The words after `send` when `words` run the mail script's send, past env assignments, `timeout` or a python interpreter; else None."""
    while words and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0]):
        words = words[1:]
    words = _skip_timeout(words)
    if words and INTERPRETER.fullmatch(os.path.basename(words[0])):
        words = words[1:]
        while words and words[0].startswith("-"):  # interpreter flags only; the script's own options stay, `--body-file` among them
            words = words[1:]
    if len(words) >= 2 and os.path.basename(words[0].replace("\\", "/")) in MAIL_COMMANDS and words[1] == "send":
        return words[2:]
    return None


def _is_body_flag(word):
    """argparse allow_abbrev (bin/mail does not turn it off) takes any prefix of the flag from `--b` up."""
    return len(word) >= 3 and BODY_FLAG.startswith(word)


def _body_file_arg(args):
    """The value of `--body-file` (or an argparse prefix of it) in the send's arguments, else None."""
    for n, word in enumerate(args):
        name, equals, value = word.partition("=")
        if equals and _is_body_flag(name):
            return value
        if _is_body_flag(word):
            return args[n + 1] if n + 1 < len(args) else None
    return None


def _read_body_file(path, cwd):
    """The file's text up to BODY_LIMIT bytes; None when it cannot be read, or a relative path has no cwd to read against."""
    path = os.path.expanduser(path)
    if not os.path.isabs(path):
        if not cwd:
            return None
        path = os.path.join(cwd, path)
    try:
        with open(path, "rb") as f:
            return f.read(BODY_LIMIT).decode("utf-8", errors="replace")
    except (OSError, ValueError):
        return None


def _escape(m):
    code = m.group(1)
    if code in ESCAPES:
        return ESCAPES[code]
    if code[0] == "x" and len(code) > 1:
        return chr(int(code[1:], 16))
    return chr(int(code, 8)) if code.isdigit() and set(code) <= set("01234567") else m.group(0)


def _unescape(text):
    """printf's backslash escapes; an unknown one stays as written."""
    return ESCAPE.sub(_escape, text)


def _printf_text(args):
    """What `printf` prints for these words: the format with its escapes, each %s from the next argument, the format
    again while arguments remain. A format with no conversion prints once and drops the arguments, as printf does."""
    if args and args[0] == "--":
        args = args[1:]
    if not args:
        return ""
    fmt, rest, pos, out = _unescape(args[0]), args[1:], 0, []
    while True:
        def fill(m):
            nonlocal pos
            if m.group() == "%%":
                return "%"
            arg = rest[pos] if pos < len(rest) else ""
            pos += 1
            return _unescape(arg) if m.group()[-1] == "b" else arg
        out.append(PRINTF_SPEC.sub(fill, fmt))
        if pos == 0 or pos >= len(rest):  # no conversion consumed an argument, or none is left
            return "".join(out)


def _piped_texts(before, cwd):
    """The text the command before a pipe writes: a cat of files, an echo, a printf, or a heredoc fed to it. None marks a file that cannot be read."""
    words = before["words"]
    name = os.path.basename(words[0]) if words else ""
    if name == "cat":
        files = [w for w in words[1:] if not w.startswith("-")]
        if files:
            return [_read_body_file(path, cwd) for path in files]
        if before["stdin_file"]:
            return [_read_body_file(before["stdin_file"], cwd)]
    elif name == "echo" and not before["here"]:
        return [" ".join(w for w in words[1:] if not re.fullmatch(r"-[neE]+", w))]
    elif name == "printf" and not before["here"]:
        return [_printf_text(words[1:])]
    return list(before["here"])


def _powershell_command(command):
    """A PowerShell command in the shell's terms: each here-string is a quoted `printf %s`, and a backslash outside one
    is a slash, because shlex reads a backslash as an escape, which would eat `bin\\mail.cmd`."""
    out, last = [], 0
    for m in HERE_STRING.finditer(command):
        text = m.group(1) if m.group(1) is not None else m.group(2)
        out.append(command[last:m.start()].replace("\\", "/") + "printf %s " + shlex.quote(text))
        last = m.end()
    return "".join(out) + command[last:].replace("\\", "/")


def _send_bodies(command, cwd, powershell):
    """For each `mail send` in the command, its body texts; a None among them is a body file that cannot be read. A
    `--body-file` path wins over a heredoc, here-string or pipe, because the mail script reads that file; `--body-file -`
    (or /dev/stdin) takes the heredoc, the redirected file or the pipe."""
    segments, sends = _segments(_powershell_command(command) if powershell else command), []
    for n, seg in enumerate(segments):
        args = _send_args(seg["words"])
        if args is None:
            continue
        path = _body_file_arg(args)
        if path and path not in STDIN_PATHS:
            sends.append([_read_body_file(path, cwd)])
        elif seg["here"]:
            sends.append(list(seg["here"]))
        elif seg["stdin_file"]:
            sends.append([_read_body_file(seg["stdin_file"], cwd)])
        else:
            before = segments[n - 1] if n and seg["piped"] else None
            sends.append(_piped_texts(before, cwd) if before and not before["to_file"] else [])
    return sends


def _shell_command(payload):
    """(command, cwd, powershell) of a Bash or PowerShell payload, else None."""
    if not isinstance(payload, dict):
        return None
    tool, tool_input = payload.get("tool_name"), payload.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if tool not in SHELL_TOOLS or not isinstance(command, str) or "send" not in command:
        return None
    cwd = payload.get("cwd")
    return command, cwd if isinstance(cwd, str) else "", tool == "PowerShell"


def mail_send_bodies(command, cwd, powershell=False):
    """The body text of each `mail send` the command runs, an empty body left out."""
    return [text for body in _send_bodies(command, cwd, powershell) for text in body if text]


def body_unreadable(payload):
    """True when a mail send in the call names a body file that cannot be read."""
    call = _shell_command(payload)
    return bool(call) and any(text is None for body in _send_bodies(*call) for text in body)
