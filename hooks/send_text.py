#!/usr/bin/env python3
"""The one reader of the message text a call sends. A guard asks it what a tool call says to another session.

send_texts(payload) -> list[str]. The payload is a PreToolUse hook payload (tool_name, tool_input, cwd). The result is
the text each send in the call carries, else []. Standard library only; a payload it cannot read gives [] and no raise.

addressed_sends(payload) -> list[(to, texts)] gives each mail send of a shell call apart: its `--to` value as the command
writes it ("" when it gives none; argparse takes `--t` and `--to=` too) and the body texts of that send. lint/_transcript.py
reads it, to pair each address with the success line of the call's result.

Sends it reads:
- SendMessage and the two send_message tools: the text field named in answered_claims.TEXT_FIELDS, the one home. The
  create_session prompt is in that table too, and is no message to a running session, so it is left out.
- A Bash or PowerShell command that runs `mail send`: a `mail`, `bin/mail` or `mail.cmd` word followed by `send` anywhere
  among a simple command's words, or in a `-c` string or `eval` text, so no wrapper (env, timeout, nice, python, `bash -c`,
  a loop, a brace group) hides it. Its body is a heredoc, a here-string, a file on stdin (`< file`, `cat file |`), the
  output of a piped producer that is a readable literal or file (echo, printf, a PowerShell string, Write-Output,
  Get-Content, through `tee`), a PowerShell here-string, or the file of `--body-file <path>`. A pipe from any other
  producer has no readable body: it is unreadable, as a body file that cannot be read is. argparse takes any prefix of `--body-file` from `--b`
  up, so `--body <path>` and `--body=<path>` name it too. The `--to` address and the other options are never part of
  the body. A command that only quotes the words runs no send.

body_unreadable(payload) -> bool is True when a mail send has a body the reader cannot give whole. A guard chooses
whether to fail closed. send_texts gives no text for such a body, except the first BODY_LIMIT bytes of a file that is
larger. The cases:
- a `--body-file` or `<` file that is missing, no regular file, or over BODY_LIMIT bytes;
- a disk file read after the same command writes or changes a file whose name a `$` or backtick hides (`> "$f"`,
  `sed -i s/a/b/ "$f"`), since that may be the body file. PowerShell's `$null` names no file;
- a body file that an earlier part of the same command writes by anything but `cat`, `printf` or `echo` (a script, `tee f`,
  `sed`, `tail`, a brace group that copies another file), or changes with `sed -i`, `cp` or `mv`: the disk holds the old
  text. A file those three write is read from the text the command writes (a heredoc, here-string, `printf` or `echo`
  text), as `--body-file`, `< file` or `cat file |`, through a `$VAR` path that an earlier `VAR=literal` sets;
- a path held in a variable the command does not set to a literal, or rebinds with `+=`, `printf -v`, `for`, `select`,
  `read` or `unset`;
- a body piped in from any other producer, or a `$` or backtick in an echo, printf or here-string body (the shell
  expands it);
- an `echo` body with a backslash escape and no leading `-E`: zsh prints the escape and bash does not;
- a send it cannot resolve: a command word held in a variable (`$CMD`, `$m send`), a `-c` or `eval` text taken from a
  variable, a send nested deeper than MAX_NESTING, or a command whose quoting never closes, when the text names `mail`
  and `send`. A command that only quotes the words (`git commit -m "mail send fix"`) is none of these.
Named limits: a `$` in a heredoc body is not read as an expansion; a file changed by anything but a redirect, `tee`,
`sed -i`, `cp` or `mv` (a script, `git checkout`, PowerShell `Set-Content`), or named there by a glob or an unset
variable, is read as it is on the disk when the hook runs (debt send-text-script-written-body); `cd` is not followed. A
`-c` text that names `send` is read as a command after any word; only after a word in SHELL_WORDS does a variable `-c`
text make a send unresolved. The TEXT_ONLY commands run neither.

The command is split with shlex, so a quoted `mail send` or `<<EOF` is one word and no command. A `--body-file` path is
read against the payload's cwd, only when it is a regular file, and at most BODY_LIMIT bytes, so a hook never reads a
large file, a FIFO or the wrong tree. No function raises.
"""
import os
import re
import shlex
import stat
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from answered_claims import TEXT_FIELDS  # noqa: E402  the send tools and their text fields (the one home)
from shared_names import CREATE_SESSION_TOOL  # noqa: E402  the one home of the create_session tool name

SEND_FIELDS = {tool: field for tool, field in TEXT_FIELDS.items() if tool != CREATE_SESSION_TOOL}
SHELL_TOOLS = ("Bash", "PowerShell")
BODY_LIMIT = 64 * 1024  # time-pinned-ok: our own read bound on a message body's size, no outside system sets it
MAIL_COMMANDS = ("mail", "mail.cmd")
# Commands that print or search their words and run none of them: `echo mail send` is no send.
TEXT_ONLY = ("echo", "printf", "grep", "egrep", "fgrep", "rg", "git")
# `bash -c`, `sh -lc`, `pwsh -Command`, `su --command`: the next word is a command.
C_FLAG = re.compile(r"-(?:[a-z]*c|command)|--command", re.I)
# A variable after `-c` is a hidden command only after one of these words, a shell or a wrapper that hands its `-c` text
# to a shell (decision guard-reads-wrapped-commands): `wc -c $f` runs no string.
SHELL_WORDS = ("sh", "bash", "zsh", "dash", "ksh", "ash", "fish", "csh", "tcsh", "pwsh", "powershell",
               "flock", "su", "runuser")
# Words that may stand before a command: the command they open or join is still an assignment or a rebinding.
# copy-of: hooks/stall_watch.py: COMMAND_STARTERS less `time`; importing stall_watch would load own_session and the stall report into a reader
COMMAND_STARTERS = ("do", "then", "else", "elif", "if", "while", "until", "{", "!")
DECLARERS = ("export", "declare", "typeset", "local", "readonly")
ASSIGNMENT = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=(.*)", re.S)
VARIABLE = re.compile(r"\$(?:([A-Za-z_][A-Za-z0-9_]*)|\{([A-Za-z_][A-Za-z0-9_]*)\})")
MAX_NESTING = 3  # time-pinned-ok: our own depth bound on nested shell wrappers, no outside system sets it
# A command text that names a mail send somewhere; with no send resolved, a variable command word makes it unresolved.
MAIL_WORD = re.compile(r"(?<![A-Za-z0-9_])mail(?:\.cmd)?(?![A-Za-z0-9_])", re.I)
SEND_WORD = re.compile(r"(?<![A-Za-z0-9_])send(?![A-Za-z0-9_])")
APPEND_ASSIGNMENT = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\+=")
ANY_FILE = ""  # the key in `written` for a change to a file with no known name; no file's absolute path is empty
# The escapes zsh's echo acts on, as bash's `echo -e` does; bash's plain echo prints them as written.
ECHO_ESCAPE = re.compile(r"\\[\\abcefnrtv0xuU]")
FILE_READERS = ("cat", "get-content", "gc", "type")
VALUE_FLAGS = ("-encoding", "-totalcount", "-head", "-tail", "-first", "-last", "-readcount", "-delimiter")
PATH_FLAGS = ("-path", "-literalpath", "-pspath")
PRINTERS = ("echo", "printf", "write-output", "write-host")
SEGMENT_CHARS = frozenset(";&|()\n")  # shlex joins a run of these into one token, such as "|\n" or "&&"
STDOUT_REDIRECTS = (">", ">>", ">&", "&>", "&>>")
STDIN_PATHS = ("-", "/dev/stdin", "/dev/fd/0")  # a --body-file value that means the heredoc or pipe, not a file
BODY_FLAG = "--body-file"
TO_FLAG = "--to"
PRINTF_SPEC = re.compile(r"%(?:%|[-+ #0]*\d*(?:\.\d+)?[a-zA-Z])")
ESCAPE = re.compile(r"\\(x[0-9a-fA-F]{1,2}|[0-7]{1,3}|.)", re.S)
# copy-of: hooks/guard_core.py: the printf subset (no E, no ?) of ANSI_C_SIMPLE; importing guard_core would load the whole guard family and git_reads into a reader
ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "a": "\a", "b": "\b", "f": "\f", "v": "\v", "e": "\x1b", "\\": "\\",
           '"': '"', "'": "'"}
# A PowerShell here-string is literal text over several lines; it is made a quoted printf so the shell lexer reads it whole.
HERE_STRING = re.compile(r"@'[ \t]*\r?\n(.*?)\r?\n'@|@\"[ \t]*\r?\n(.*?)\r?\n\"@", re.S)
WORD_START = frozenset(" \t\r\n;&|()")
# A PowerShell string that starts a statement and is piped on is output text: `"text" | mail.cmd send`.
PS_STRING_PIPE = re.compile(r"""(^|[;&|(\n]\s*)("(?:[^"`]|`.)*"|'(?:[^']|'')*')(?=\s*\|)""", re.S)
# A numbered fd redirect (2>&1, 3>file) is no word of the command. A quoted string is kept whole so one inside is not cut.
FD_REDIRECT = re.compile(r"""("(?:\\.|[^"\\])*"|'[^']*')|(?<![\w])[2-9]>(?:&\d+|>?\s*[^\s|;&<>()]+)""")


def send_texts(payload):
    """The text each send of the call carries, in order; [] for no send or a payload that cannot be read."""
    if not isinstance(payload, dict):
        return []
    tool, tool_input = payload.get("tool_name"), payload.get("tool_input")
    if not isinstance(tool, str) or not isinstance(tool_input, dict):
        return []
    if tool in SEND_FIELDS:
        text = tool_input.get(SEND_FIELDS[tool])
        return [text] if isinstance(text, str) and text else []
    call = _shell_command(payload)
    return mail_send_bodies(*call) if call else []


def _scan(text, quote=""):
    """(text without shell comments, the quote still open at its end). A `#` that starts a word outside quotes runs to
    the end of its line; shlex's own commenters read a `#` inside a word (`--re abc#1`) as a comment too, which hid the
    heredoc after it. `quote` carries an open quote in from the lines before, so one pass over the lines is enough."""
    out, i = [], 0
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
    return "".join(out), quote


def _tokens(chunk):
    """The shell words and separators of one chunk of command text; ValueError when a quote is left open."""
    chunk = FD_REDIRECT.sub(lambda m: m.group(1) or "", _scan(chunk)[0])
    lex = shlex.shlex(chunk, posix=True, punctuation_chars=";&|<>()\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    return list(lex)


def _dynamic(text):
    """True when the shell would expand the text: a `$` or a backtick. The reader cannot know what it becomes."""
    return "$" in text or "`" in text


def _continues(line):
    """True when the line ends in an odd run of backslashes, which joins it to the next line."""
    line = line.rstrip("\r")
    return (len(line) - len(line.rstrip("\\"))) % 2 == 1


def _segments(command):
    """The command's simple commands as dicts: words, piped (stdin comes from the command before), here (the heredoc
    and here-string bodies fed to it), stdin_file (the path of `< file`) and to_file (stdout goes to a file). A line
    whose quote is open joins the next line. A backslash-newline joins lines outside a heredoc body only: inside a
    heredoc a trailing backslash is text, and the terminator line still ends it. Empty when the quoting never closes."""
    lines, segments, i = command.split("\n"), [], 0
    new = lambda piped: {"words": [], "piped": piped, "here": [], "stdin_file": "", "to_file": False,  # noqa: E731
                         "writes": [], "appends": set()}

    def take(quote=""):
        # the continuation is read on the line without its comment, so a comment that ends in a backslash joins nothing
        nonlocal i
        line, i = lines[i], i + 1
        while _continues(_scan(line, quote)[0]) and i < len(lines):
            line, i = line.rstrip("\r")[:-1] + " " + lines[i], i + 1
        return line

    cur = new(False)
    while i < len(lines):
        parts = [take()]
        quote = _scan(parts[0])[1]
        while quote:  # one scan per line; tokenizing waits until the quote closes, so a long string costs one pass
            if i >= len(lines):
                return []
            parts.append(take(quote))
            quote = _scan(parts[-1], quote)[1]
        try:
            tokens = _tokens("\n".join(parts))
        except ValueError:
            return []
        j = 0
        while j < len(tokens):
            tok = tokens[j]
            if tok and set(tok) <= SEGMENT_CHARS:  # an empty word (`''`) is a word, no separator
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
                cur["here"].append(None if _dynamic(tokens[j + 1]) else tokens[j + 1])
                j += 1
            elif tok in STDOUT_REDIRECTS + ("<", "<&") and j + 1 < len(tokens):
                cur["to_file"] = cur["to_file"] or tok in STDOUT_REDIRECTS
                if tok in STDOUT_REDIRECTS:
                    cur["writes"].append(tokens[j + 1])
                    if tok.endswith(">>"):
                        cur["appends"].add(tokens[j + 1])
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


def _first_word(words):
    """The command word: the first that is no leading `VAR=value`, else ''."""
    return next((w for w in words if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", w)), "")


def _text_only(words):
    """True when the command only prints or searches its words, so neither a send nor a `-c` string in it runs."""
    return os.path.basename(_first_word(words)) in TEXT_ONLY


def _c_flags(words, shells_only=True):
    """The index of each `-c` flag after the command word, so the word after it may be a command string. With
    `shells_only`, only a flag that follows a word in SHELL_WORDS."""
    names = (re.sub(r"\.exe$", "", os.path.basename(w.replace("\\", "/")).lower()) for w in words)
    first = next((n for n, name in enumerate(names) if name in SHELL_WORDS), len(words)) if shells_only else 0
    return [n for n in range(first + 1, len(words) - 1) if C_FLAG.fullmatch(words[n])]


def _dynamic_command(words):
    """True when the command word, or the text of a `-c` flag or `eval`, is held in a variable or a substitution."""
    if _text_only(words):
        return False
    first = _first_word(words)
    if first[:1] in ("$", "`"):
        return True
    if any(_dynamic(words[n + 1]) for n in _c_flags(words)):
        return True
    return first == "eval" and any(_dynamic(w) for w in words[1:])


def _send_args(words):
    """The words after `send` when `words` run the mail script's send, else None. The script is found by its word, not
    by what wraps it: a `mail`, `bin/mail` or `mail.cmd` word followed by `send`, after any wrapper or interpreter."""
    if _text_only(words):
        return None
    for n in range(len(words) - 1):
        if words[n + 1] == "send" and os.path.basename(words[n].replace("\\", "/")) in MAIL_COMMANDS:
            return words[n + 2:]
    return None


def _inner_commands(words):
    """The command text a word list runs from a string: the word after a `-c` flag, or the words of an `eval`. Every
    command's `-c` text is read, so a wrapper in no list (`script`, `sg`) hides no send."""
    for n in _c_flags(words, shells_only=False):
        if "send" in words[n + 1]:
            yield words[n + 1]
    if words and words[0] == "eval":
        yield " ".join(words[1:])


def _is_flag(word, flag):
    """argparse allow_abbrev (bin/mail does not turn it off) takes any prefix of a flag from its first letter up."""
    return len(word) >= 3 and flag.startswith(word)


def _to_arg(args):
    """The value of `--to` (or an argparse prefix of it) in the send's arguments, the last one as argparse keeps it, else ""."""
    to = ""
    for n, word in enumerate(args):
        name, equals, value = word.partition("=")
        if _is_flag(name, TO_FLAG):
            to = value if equals else (args[n + 1] if n + 1 < len(args) else "")
    return to


def _body_file_arg(args):
    """The value of `--body-file` (or an argparse prefix of it) in the send's arguments, else None."""
    for n, word in enumerate(args):
        name, equals, value = word.partition("=")
        if equals and _is_flag(name, BODY_FLAG):
            return value
        if _is_flag(word, BODY_FLAG):
            return args[n + 1] if n + 1 < len(args) else None
    return None


class _Clipped(str):
    """The first BODY_LIMIT bytes of a larger file: text the reader gives, and a body it did not read whole."""


def _body_path(path, cwd):
    """The file's absolute normal path; None for a relative path with no cwd to read against."""
    path = os.path.expanduser(path)
    if not os.path.isabs(path):
        if not cwd:
            return None
        path = os.path.join(cwd, path)
    return os.path.normpath(path)


def _read_body_file(path, cwd):
    """The file's text up to BODY_LIMIT bytes (a _Clipped when the file holds more); None when it cannot be read, is no
    regular file, or a relative path has no cwd to read against. The type is read from the open descriptor, and the open
    does not block, so a FIFO with no writer or a device is refused before any read."""
    path = _body_path(path, cwd)
    if path is None:
        return None
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
    except (OSError, ValueError):
        return None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        with open(fd, "rb", closefd=False) as f:
            data = f.read(BODY_LIMIT + 1)
        text = data[:BODY_LIMIT].decode("utf-8", errors="replace")
        return _Clipped(text) if len(data) > BODY_LIMIT else text
    except OSError:
        return None
    finally:
        os.close(fd)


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


def _reader_files(words):
    """The files `cat`, `Get-Content` and their kin name: a -Path value, else each word that is no flag or flag value."""
    files, args, n = [], words[1:], 0
    while n < len(args):
        flag = args[n].lower()
        if flag in PATH_FLAGS and n + 1 < len(args):
            files.append(args[n + 1])
            n += 2
        elif flag in VALUE_FLAGS:
            n += 2
        else:
            if not args[n].startswith("-"):
                files.append(args[n])
            n += 1
    return files


def _printed(name, words, raw=False):
    """What `printf`, `echo` or another printer prints for its words; None when a `$` or backtick makes it unknown. `raw`
    gives the bytes it writes to a file or pipe, so `echo` and its kin end in their newline. `echo` reads `-n`, `-e`
    and `-E` only before its text; PowerShell's printers take their flags anywhere. An `echo` escape gives None too."""
    if name == "printf":
        return None if any(_dynamic(w) for w in words[1:]) else _printf_text(words[1:])
    args, options, flags = words[1:], words[1:], r"-(?:[neE]+|nonewline|inputobject)"
    if name == "echo":
        options, flags = [], r"-(?:nonewline|inputobject)"
        while args and re.fullmatch(r"-[neE]+", args[0]):
            options.append(args.pop(0))
    text = " ".join(w for w in args if not re.fullmatch(flags, w, re.I))
    if name == "echo" and ECHO_ESCAPE.search(text) and re.findall("[eE]", "".join(options))[-1:] != ["E"]:
        return None
    if raw and not any(re.fullmatch(r"-(?:[eE]*n[neE]*|nonewline)", w, re.I)
                       for w in options + [w for w in args if re.fullmatch(flags, w, re.I)]):
        text += "\n"
    return None if _dynamic(text) else text


def _stdin_texts(segments, n, read, raw=False):
    """The text fed to segment n: its heredoc, its `< file`, or what the command piped into it prints, when that is a
    readable literal or file (a cat of files, an echo or printf, a PowerShell Write-Output or Get-Content, a pass
    through `tee`). Any other producer gives [None]: its output is not known. `read(path, raw)` gives a file's text;
    `raw` gives the bytes fed, with the newline a heredoc or here-string ends in. A loop, so a long pipe chain cannot
    recurse."""
    while True:
        seg = segments[n]
        if seg["here"]:
            return [text + "\n" if raw and text is not None else text for text in seg["here"]]
        if seg["stdin_file"]:
            return [read(seg["stdin_file"], raw)]
        if not (seg["piped"] and n):
            return []
        n -= 1
        seg, words = segments[n], segments[n]["words"]
        if seg["to_file"]:
            return []
        name = os.path.basename(words[0]).lower() if words else ""
        if name in FILE_READERS and _reader_files(words):
            return [read(path, raw) for path in _reader_files(words)]
        if name in PRINTERS or name == "printf":
            return [_printed(name, words, raw)]
        if words and name not in FILE_READERS and name != "tee":
            return [None]


def _ps_string(token):
    """The text of a PowerShell quoted string: `` `n `` and `` `" `` in double quotes, a doubled quote in single quotes."""
    inner = token[1:-1]
    if token[0] == "'":
        return inner.replace("''", "'")
    return re.sub(r"`(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), inner, flags=re.S)


def _powershell_plain(text):
    """Text outside a here-string with a backslash as a slash, because shlex reads a backslash as an escape, which would
    eat `bin\\mail.cmd`; a piped statement-leading string becomes a quoted `printf %s`, the shell form of its output."""
    out, last = [], 0
    for m in PS_STRING_PIPE.finditer(text):
        out.append(text[last:m.start()].replace("\\", "/") + m.group(1) + "printf %s "
                   + shlex.quote(_ps_string(m.group(2))))
        last = m.end()
    out.append(text[last:].replace("\\", "/"))
    return "".join(out)


def _powershell_command(command):
    """A PowerShell command in the shell's terms: each here-string is a quoted `printf %s` so the shell lexer reads it whole."""
    out, last = [], 0
    for m in HERE_STRING.finditer(command):
        text = m.group(1) if m.group(1) is not None else m.group(2)
        out.append(_powershell_plain(command[last:m.start()]) + "printf %s " + shlex.quote(text))
        last = m.end()
    return "".join(out) + _powershell_plain(command[last:])


def _expand(word, env):
    """The word with each `$VAR` or `${VAR}` that `env` holds replaced by its literal value; a variable it does not hold
    stays as written, so the word still has a `$`."""
    return VARIABLE.sub(lambda m: env.get(m.group(1) or m.group(2), m.group(0)), word)


def _assigned(words, env):
    """Record the `VAR=literal` assignments of a segment that only assigns (`f=old.md`, `export f=old.md`). A value with a
    `$` or backtick is not literal, and a `+=`, `printf -v`, `for`, `select`, `read` or `unset` rebinding is not known:
    the variable is dropped, so a later path through it stays unresolved."""
    while words and words[0] in COMMAND_STARTERS:
        words = words[1:]
    for m in filter(None, map(APPEND_ASSIGNMENT.match, words)):
        env.pop(m.group(1), None)
    if words and words[0] == "printf" and len(words) > 1 and words[1].startswith("-v"):
        env.pop(words[1][2:] or "".join(words[2:3]), None)
        return
    if words and words[0] in ("for", "select", "read", "unset"):
        for name in words[1:2] if words[0] in ("for", "select") else words[1:]:
            env.pop(name, None)
        return
    names = words[1:] if words and words[0] in DECLARERS else words
    if not names or not all(ASSIGNMENT.fullmatch(w) for w in names):
        return
    for w in names:
        name, value = ASSIGNMENT.fullmatch(w).groups()
        value = _expand(value, env)
        if _dynamic(value):
            env.pop(name, None)
        else:
            env[name] = value


def _written_text(segments, n, read, target, prior):
    """The bytes segment n leaves in `target`: a `cat` with no file argument writes its heredoc, here-string, `< file` or
    piped text; `printf` and `echo` write what they print. `>>` appends to the bytes the call wrote before (`prior`).
    None for any other writer (a script, `tee`, `sed`, `tail`, a brace group's last command, `cat file`), whose output
    the reader cannot know, and for an append to a file the call has not written."""
    seg = segments[n]
    words = seg["words"]
    name = os.path.basename(words[0]).lower() if words else ""
    if "}" in words:
        return None
    if name == "cat" and not _reader_files(words):
        texts = _stdin_texts(segments, n, read, raw=True)
        text = texts[0] if len(texts) == 1 and isinstance(texts[0], str) and not isinstance(texts[0], _Clipped) else None
    elif name in PRINTERS or name == "printf":
        text = _printed(name, words, raw=True)
    else:
        return None
    if target in seg["appends"]:
        return None if text is None or prior is None else prior + text
    return text


def _sed_files(args):
    """The words of a `sed -i` that may name a file: not its script, so a `$` in `$d` or `s/x$//` hides no file name. The
    script is the first operand, or the value of each `-e` or `-f`. A `.bak` word after `-i` is BSD sed's suffix."""
    files, scripted, n = [], False, 0
    while n < len(args):
        word = args[n]
        if re.fullmatch(r"-[nErsz]*[ef]|--expression|--file", word):
            scripted, n = True, n + 2
            continue
        if word.startswith(("--expression=", "--file=")):
            scripted = True
        elif word and not word.startswith("-") and not (word.startswith(".") and n and args[n - 1] == "-i"):
            files.append(word)
        n += 1
    return files if scripted else files[1:]


def _changed_by(words):
    """The paths `sed -i`, `cp` or `mv` changes. Over-read on purpose: every file operand of `sed -i`, every operand of
    `mv`, and for `cp` and `mv` the destination and, as it may be a folder, each source's name in it."""
    if _text_only(words):
        return []
    for n, word in enumerate(words):
        name = os.path.basename(word)
        if name not in ("sed", "cp", "mv"):
            continue
        args = words[n + 1:]
        operands = [a for a in args if a and not a.startswith("-")]
        if name == "sed":
            return _sed_files(args) if any(re.match(r"--in-place|-[nErsz]*i", a) for a in args) else []
        folders = [a.partition("=")[2] for a in args if a.startswith("--target-directory=")]
        folders += [args[i + 1] for i, a in enumerate(args[:-1]) if a in ("-t", "--target-directory")]
        dest = folders[0] if folders else operands[-1] if operands else ""
        if not dest:
            return []
        inside = [os.path.join(dest, os.path.basename(a.rstrip("/"))) for a in operands if a != dest]
        return (operands if name == "mv" else [dest]) + inside
    return []


def _written_by(words, writes):
    """The files a simple command writes: its stdout redirect targets, and the files `tee` names."""
    files = list(writes)
    if words and os.path.basename(words[0]).lower() == "tee":
        files += [w for w in words[1:] if not w.startswith("-")]
    return files


def _names_a_send(command):
    """True when the command text holds a `mail` word and a `send` word, however they are quoted or held."""
    return bool(MAIL_WORD.search(command) and SEND_WORD.search(command))


def _send_bodies(command, cwd, powershell, outer=None, depth=0, written=None, env=None):
    """For each `mail send` in the command, (the words after `send`, its body texts); a None among the texts is a body
    that cannot be read, and None for the words is a send that cannot be resolved. A
    `--body-file` path wins over a heredoc, here-string or pipe, because the mail script reads that file; `--body-file -`
    (or /dev/stdin) takes the heredoc, the redirected file or the pipe. A send inside a `-c` string or `eval` takes the
    input of the command that runs the string when the string feeds it none (`outer` reads that input). `written` holds
    the files that commands before this text write or change, each with the bytes the call writes to it (None when the
    reader cannot know them): a read of one gets those bytes, never the old text on the disk. After a change to a file
    with no known name (ANY_FILE in `written`), a read of any other file gets None. `env` holds the
    `VAR=literal` assignments before this text, so `"$f"` in a file path reads as its value.
    A text that names a send it cannot resolve gives one (None, [None]): quoting that never closes, a command word held in a
    variable, a `-c` text from a variable, or a send nested past MAX_NESTING."""
    segments, sends = _segments(_powershell_command(command) if powershell else command), []
    unresolved = _names_a_send(command)
    if not segments and command.strip() and unresolved:
        return [(None, [None])]
    written, env = dict(written or {}), dict(env or {})

    def resolve(path):
        """The absolute path `path` names; None when a variable in it is not known, or with no cwd for a relative one."""
        path = _expand(path, env)
        return None if _dynamic(path) else _body_path(path, cwd)

    def read(path, raw=False):
        """A file's text as this point of the command sees it. A file the call wrote gives its written bytes; unless
        `raw`, without the last newline, as a heredoc body on stdin reads."""
        file = resolve(path)
        if file is None:
            return None
        if file not in written:
            return None if ANY_FILE in written else _read_body_file(file, cwd)
        text = written[file]
        return text if raw or text is None or not text.endswith("\n") else text[:-1]

    def change(path, text_of=lambda prior: None):
        """Record that `path` is written or changed, with the bytes `text_of` gives from those the call wrote before."""
        file = resolve(path)
        if file:
            written[file] = text_of(written.get(file))
        elif _dynamic(_expand(path, env)) and not (powershell and path.lower() == "$null"):
            written.update(dict.fromkeys([*written, ANY_FILE]))  # it may be any file, one written before included

    for n, seg in enumerate(segments):
        args = _send_args(seg["words"])
        if args is None:
            inners = [] if _text_only(seg["words"]) else list(_inner_commands(seg["words"]))
            if depth < MAX_NESTING:
                feed = lambda n=n: _stdin_texts(segments, n, read)  # noqa: E731
                for inner in inners:
                    sends.extend(_send_bodies(inner, cwd, False, feed, depth + 1, written, env))
            elif inners and unresolved:
                sends.append((None, [None]))
            if unresolved and _dynamic_command(seg["words"]):
                sends.append((None, [None]))
        else:
            path = _body_file_arg(args)
            if path and path not in STDIN_PATHS:
                sends.append((args, [read(path)]))
            else:
                sends.append((args, _stdin_texts(segments, n, read) or (outer() if outer else [])))
        _assigned(seg["words"], env)
        for path in _changed_by(seg["words"]) if args is None else []:
            change(path)
        for target in _written_by(seg["words"], seg["writes"]):
            change(target, lambda prior: _written_text(segments, n, read, target, prior))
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
    return [text for _, body in _send_bodies(command, cwd, powershell) for text in body if text]


def addressed_sends(payload):
    """(to, texts) of each `mail send` the call runs, in order: its `--to` value and the texts send_texts gives for it.
    [] for no send or a payload that cannot be read. A send that cannot be resolved has no address and is left out."""
    call = _shell_command(payload)
    return [(_to_arg(args), [text for text in body if text])
            for args, body in (_send_bodies(*call) if call else []) if args is not None]


def body_unreadable(payload):
    """True when a mail send in the call has a body that cannot be given whole (see the module docstring)."""
    call = _shell_command(payload)
    return bool(call) and any(text is None or isinstance(text, _Clipped)
                              for _, body in _send_bodies(*call) for text in body)
